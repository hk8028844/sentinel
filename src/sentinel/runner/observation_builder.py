"""ObservationBuilder: turns one raw CybORG observation into an immutable Observation."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Iterator, Optional

from sentinel.model.finding import FileFinding
from sentinel.model.mission_phase import mission_phase, phase_sizes
from sentinel.model.observation import SUCCESS_VALUES, Observation
from sentinel.model.security_event import SecurityEvent

_NOT_HOSTS = ("action", "success", "message")


def _success_name(value: Any) -> str:
    """'TRUE', 'FALSE', 'UNKNOWN' or 'IN_PROGRESS' from a CybORG TernaryEnum or a string."""
    if value is None:
        return "UNKNOWN"
    name = getattr(value, "name", None) or str(value)
    name = name.split(".")[-1].upper()
    if name not in SUCCESS_VALUES:
        raise ValueError(f"unknown success value {value!r}")
    return name


def _opt_str(value: Any) -> Optional[str]:
    return None if value is None else str(value)


def _opt_int(value: Any) -> Optional[int]:
    return None if value is None else int(value)


def _host_ip(entry: Mapping) -> Optional[str]:
    for iface in entry.get("Interface") or ():
        if isinstance(iface, Mapping) and iface.get("ip_address") is not None:
            return str(iface["ip_address"])
    return None


def _events(raw: Mapping, step: int) -> Iterator[SecurityEvent]:
    for host, entry in raw.items():
        if host in _NOT_HOSTS or not isinstance(entry, Mapping):
            continue
        host_ip = _host_ip(entry)
        if host_ip is None:
            continue
        for proc in entry.get("Processes") or ():
            if not isinstance(proc, Mapping):
                continue
            pid = _opt_int(proc.get("PID"))
            connections = proc.get("Connections") or ()
            if connections:
                for conn in connections:
                    yield SecurityEvent(
                        step=step,
                        host=host,
                        local_ip=str(conn.get("local_address", host_ip)),
                        local_port=_opt_int(conn.get("local_port")),
                        remote_ip=_opt_str(conn.get("remote_address")),
                        remote_port=_opt_int(conn.get("remote_port")),
                        pid=pid,
                    )
            elif pid is not None:
                yield SecurityEvent(step=step, host=host, local_ip=host_ip, pid=pid)


def _findings(raw: Mapping, step: int) -> Iterator[FileFinding]:
    """Files listed under 'Files' in a host entry (what a finished Analyse returns)."""
    for host, entry in raw.items():
        if host in _NOT_HOSTS or not isinstance(entry, Mapping):
            continue
        for f in entry.get("Files") or ():
            if not isinstance(f, Mapping) or not f.get("File Name"):
                continue
            yield FileFinding(
                step=step,
                host=host,
                name=str(f["File Name"]),
                path=str(f.get("Path", "")),
                density=float(f.get("Density", 0.0)),
            )


def _message_sequence(value: Any) -> Sequence:
    """Converts a simulator array to a Python sequence without importing NumPy."""
    tolist = getattr(value, "tolist", None)
    if callable(tolist):
        value = tolist()
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        raise ValueError("message blocks and rows must be sequences")
    return value


def _messages(value: Any) -> tuple[tuple[bool, ...], ...]:
    """Copies message bits after checking that they are binary."""
    if value is None:
        return ()
    rows = []
    for row in _message_sequence(value):
        bits = tuple(_message_sequence(row))
        if any(not isinstance(bit, int) or bit not in (0, 1) for bit in bits):
            raise ValueError("message bits must be bools or integers 0 and 1")
        rows.append(tuple(bool(bit) for bit in bits))
    return tuple(rows)


class ObservationBuilder:
    """Builds Observations from the raw dictionaries that the CybORG wrapper returns.

    Abstraction function:
        AF(_total_steps) is a translator from CybORG's raw observation dictionaries to
        Observations, for episodes that last _total_steps steps.

    Rep invariant:
      - _total_steps is an integer >= 3 (not a bool).

    Representation exposure: none. The only state is one int. build() copies everything
    it reads out of the raw dictionary into new immutable values (strings, ints, bools,
    tuples), so changing the dictionary afterwards cannot change an Observation.

    The builder keeps no state between calls.
    """

    def __init__(self, total_steps: int = 500) -> None:
        """Creates a builder for episodes of a given length.

        Requires: total_steps is an integer >= 3 (the episode length used to work out
        the mission phase).
        Ensures: the builder satisfies the rep invariant.

        Args:
            total_steps: The episode length.

        Raises:
            ValueError: if total_steps is not an integer of at least 3.
        """
        phase_sizes(total_steps)  # raises ValueError if total_steps is too small
        self._total_steps = total_steps
        assert self._check_rep()

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        assert (
            isinstance(self._total_steps, int)
            and not isinstance(self._total_steps, bool)
            and self._total_steps >= 3
        ), "total_steps must be an integer >= 3"
        return True

    def build(self, raw: Mapping, agent: str, step: int) -> Observation:
        """The Observation for one defender after `step` environment steps (0 = right after reset).

        - The reset view (step 0) lists every host the defender owns. That is not an alert,
          so it creates no events.
        - After that, every process or connection entry in the raw dictionary becomes one
          SecurityEvent, keyed by host name (IPs are not unique per host). Host entries
          without an IP address are skipped.
        - A finished Analyse lists suspicious files under 'Files'. Each becomes one
          FileFinding. A host entry with no IP can still hold findings.
        - A missing 'action', 'success' or 'message' key is allowed: CybORG leaves them out
          at reset and while a defender is busy.

        Requires: raw is a mapping shaped like a CybORG observation, agent is a non-empty
        string, 0 <= step < total_steps, and every message in raw is a sequence of
        eight bools or binary integers (including simulator arrays of these values).
        Ensures: the result satisfies the Observation rep invariant; its phase is
        mission_phase(step); it shares no mutable state with raw; raw is not changed.

        Args:
            raw: One agent's raw observation dictionary from the wrapper.
            agent: The blue agent's name.
            step: Environment steps done so far.

        Returns:
            The immutable Observation.

        Raises:
            ValueError: if raw is not a mapping, the step is outside the episode,
                a message is malformed, or the data breaks an Observation invariant.
        """
        assert self._check_rep()
        if not isinstance(raw, Mapping):
            raise ValueError("raw must be a mapping")
        phase = mission_phase(step, self._total_steps)
        action = raw.get("action")
        result = Observation(
            step=step,
            agent=agent,
            phase=phase,
            success=_success_name(raw.get("success")),
            last_action=None if action is None else str(action),
            events=() if step == 0 else tuple(_events(raw, step)),
            findings=() if step == 0 else tuple(_findings(raw, step)),
            messages=_messages(raw.get("message")),
        )
        assert result.phase == phase
        assert self._check_rep()
        return result
