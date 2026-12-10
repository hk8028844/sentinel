"""StepPool: lets the five defenders decide at the same time, with a timeout."""

from __future__ import annotations

from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor, wait
from typing import Optional

from sentinel.model.observation import Observation
from sentinel.runner.defender import Defender, Move

MAX_WORKERS = 4


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


class StepPool:
    """Runs Defender.choose for every defender in a step, on a pool of threads (FR-21).

    Each defender has its own policy and its own memory, and each is given only its own
    Observation, so the five decisions do not depend on each other and can run in any order.
    The result is always returned in sorted defender order, so a run with threads gives exactly
    the same Moves as a run without them. With workers == 1 no thread is used at all.

    A timeout protects the run from a policy that never returns. Python cannot kill a running
    thread, so after a timeout the pool is closed for good and the stuck thread is left behind.

    Abstraction function:
        AF(_workers, _timeout, _executor, _closed) is a pool that decides with _workers
        threads (or in the calling thread when _workers == 1) and gives up on a step that takes
        longer than _timeout seconds (never, if _timeout is None). _closed says the pool can no
        longer be used.

    Rep invariant:
      - _workers is an integer from 1 to MAX_WORKERS.
      - _timeout is None or a number > 0.
      - _executor is None exactly when _workers == 1 or the pool is closed; otherwise it is the
        thread pool used for the decisions.
      - _closed is a bool.

    Representation exposure: none of the fields is returned. choose_all() returns a new dict
    of immutable Moves.
    """

    def __init__(self, workers: int = 1, timeout: Optional[float] = None) -> None:
        """Creates a pool.

        Requires: workers is an integer from 1 to MAX_WORKERS. timeout is None or a
        number > 0 (seconds, excluding bool).
        Ensures: no thread has been started yet and the pool is open.

        Args:
            workers: How many threads decide at once, up to four. 1 means no threads.
            timeout: The longest a whole step of decisions may take, in seconds, or None.

        Raises:
            ValueError: if workers is outside 1..MAX_WORKERS or is not an integer, or
                if timeout is neither None nor a positive number.
        """
        if not _is_int(workers) or not 1 <= workers <= MAX_WORKERS:
            raise ValueError(f"workers must be an integer from 1 to {MAX_WORKERS}")
        if timeout is not None and (
            isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not timeout > 0
        ):
            raise ValueError("timeout must be None or a number > 0")
        self._workers = workers
        self._timeout = timeout
        self._executor: Optional[ThreadPoolExecutor] = (
            ThreadPoolExecutor(max_workers=workers, thread_name_prefix="sentinel-step") if workers > 1 else None
        )
        self._closed = False
        assert self._check_rep()

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        assert _is_int(self._workers) and 1 <= self._workers <= MAX_WORKERS, "worker count out of range"
        assert self._timeout is None or (
            not isinstance(self._timeout, bool) and isinstance(self._timeout, (int, float)) and self._timeout > 0
        ), "timeout must be None or > 0"
        assert isinstance(self._closed, bool), "closed must be a bool"
        if self._workers == 1 or self._closed:
            assert self._executor is None, "no executor expected"
        else:
            assert isinstance(self._executor, ThreadPoolExecutor), "an open pool needs an executor"
        return True

    def choose_all(
        self,
        defenders: Mapping[str, Defender],
        observations: Mapping[str, Observation],
    ) -> dict[str, Move]:
        """Asks every defender for its Move for this step.

        Requires: the pool is open; defenders and observations are non-empty mappings with the
        same keys, and observations[name] is for defender `name`.
        Ensures: the result has one Move per defender, in sorted name order, equal to what a
        serial loop over the sorted names would give. If the step takes longer than the timeout,
        the pool is closed and TimeoutError is raised. If a defender raises, that error is raised
        (the first one in sorted order) after all decisions have finished.

        Args:
            defenders: The defenders, by name.
            observations: Each defender's Observation for this step, by name.

        Returns:
            A new dict from defender name to Move, in sorted name order.

        Raises:
            RuntimeError: if the pool has been closed.
            ValueError: if the mappings are empty or have different keys, or a defender rejects
                its observation or policy answer.
            TimeoutError: if the decisions did not finish within the timeout.
        """
        assert self._check_rep()
        if self._closed:
            raise RuntimeError("the pool is closed")
        if not isinstance(defenders, Mapping) or not isinstance(observations, Mapping) or not defenders:
            raise ValueError("defenders and observations must be non-empty mappings")
        if set(defenders) != set(observations):
            raise ValueError("defenders and observations must have the same keys")
        names = sorted(defenders)
        if self._executor is None:
            result = {name: defenders[name].choose(observations[name]) for name in names}
            assert self._check_rep()
            return result
        futures = {name: self._executor.submit(defenders[name].choose, observations[name]) for name in names}
        _, not_done = wait(futures.values(), timeout=self._timeout)
        if not_done:
            self._shutdown()
            raise TimeoutError(f"the defenders did not decide within {self._timeout} seconds")
        result = {name: futures[name].result() for name in names}
        assert self._check_rep()
        return result

    def _shutdown(self) -> None:
        """Closes the pool without waiting for threads that are still running."""
        executor, self._executor, self._closed = self._executor, None, True
        if executor is not None:
            executor.shutdown(wait=False, cancel_futures=True)
        assert self._check_rep()

    def close(self) -> None:
        """Releases the threads. Safe to call more than once.

        Requires: nothing.
        Ensures: the pool is closed; later choose_all() calls raise RuntimeError. Running
        decisions are waited for, so no thread is left behind by a normal close.
        """
        assert self._check_rep()
        executor, self._executor, self._closed = self._executor, None, True
        if executor is not None:
            executor.shutdown(wait=True)
        assert self._check_rep()
