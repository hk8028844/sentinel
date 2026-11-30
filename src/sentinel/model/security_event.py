"""SecurityEvent: one process/connection entry that a defender's monitor reported."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Optional

MAX_DETAILS = 500
MAX_PORT = 65535


def _is_int(value: object) -> bool:
    """True for a real integer. bool is excluded: True is not a step, a port or a PID."""
    return isinstance(value, int) and not isinstance(value, bool)


def _ip_error(value: object, name: str) -> Optional[str]:
    # ipaddress rejects leading zeros (e.g. "10.0.90.002") on Python 3.10
    if not isinstance(value, str):
        return f"{name} must be a string"
    try:
        ipaddress.IPv4Address(value)
    except ValueError:
        return f"{name} must be a valid IPv4 address"
    return None


def _port_error(value: object, name: str) -> Optional[str]:
    if value is None:
        return None
    if not _is_int(value) or not 0 <= value <= MAX_PORT:
        return f"{name} must be between 0 and {MAX_PORT}"
    return None


@dataclass(frozen=True)
class SecurityEvent:
    """An immutable record of one monitor alert entry on one host (a TelemetryRecord).

    Abstraction function:
        AF(step, host, local_ip, local_port, remote_ip, remote_port, details, pid) is one
        entry of a monitor alert: at `step`, `host` showed a process or connection with
        the given local end, remote end and process id. Fields that are None were not
        reported.

    Rep invariant:
      - step is an integer >= 0 (not a bool).
      - host is a non-empty string (hosts are identified by name, not IP).
      - local_ip, and remote_ip if given, are valid IPv4 addresses.
      - ports, if given, are integers in 0..65535 (not bools).
      - pid, if given, is a non-negative integer (not a bool).
      - len(details) <= 500.

    Representation exposure: none. Every field is an int, a str or None, all immutable,
    and the dataclass is frozen, so no defensive copy is needed.

    The event does not say whether the activity is malicious. That is the policy's
    decision.
    """

    step: int
    host: str
    local_ip: str
    local_port: Optional[int] = None
    remote_ip: Optional[str] = None
    remote_port: Optional[int] = None
    details: str = ""
    pid: Optional[int] = None

    def _rep_error(self) -> Optional[str]:
        """The first broken rep-invariant clause as text, or None if the rep is sound."""
        if not _is_int(self.step) or self.step < 0:
            return "step must be an integer >= 0"
        if not isinstance(self.host, str) or not self.host:
            return "host must be a non-empty string"
        problem = _ip_error(self.local_ip, "local_ip")
        if problem is None and self.remote_ip is not None:
            problem = _ip_error(self.remote_ip, "remote_ip")
        if problem is None:
            problem = _port_error(self.local_port, "local_port") or _port_error(
                self.remote_port, "remote_port"
            )
        if problem is not None:
            return problem
        if not isinstance(self.details, str) or len(self.details) > MAX_DETAILS:
            return f"details must be a string of at most {MAX_DETAILS} characters"
        if self.pid is not None and (not _is_int(self.pid) or self.pid < 0):
            return "pid must be a non-negative integer"
        return None

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        problem = self._rep_error()
        assert problem is None, f"SecurityEvent rep invariant broken: {problem}"
        return True

    def __post_init__(self) -> None:
        """Rejects an event that breaks the rep invariant.

        Requires: nothing about the arguments (they are checked here).
        Ensures: the new event satisfies the rep invariant.

        Raises:
            ValueError: if any field breaks the rep invariant.
        """
        problem = self._rep_error()
        if problem is not None:
            raise ValueError(problem)
        assert self._check_rep()
