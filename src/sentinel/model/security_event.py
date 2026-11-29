"""SecurityEvent: one process/connection entry that a defender's monitor reported."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from typing import Optional

MAX_DETAILS = 500
MAX_PORT = 65535


def _check_ip(value: str, name: str) -> None:
    # ipaddress rejects leading zeros (e.g. "10.0.90.002") on Python 3.10
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string")
    ipaddress.IPv4Address(value)  # raises ValueError if invalid


def _check_port(value: Optional[int], name: str) -> None:
    if value is None:
        return
    if not isinstance(value, int) or not 0 <= value <= MAX_PORT:
        raise ValueError(f"{name} must be between 0 and {MAX_PORT}")


@dataclass(frozen=True)
class SecurityEvent:
    """An immutable record of one monitor alert entry on one host.

    Invariants (checked on creation):
      - step >= 0
      - host is a non-empty string (hosts are identified by name, not IP)
      - local_ip, and remote_ip if given, are valid IPv4 addresses
      - ports, if given, are in 0..65535
      - pid, if given, is a non-negative integer
      - len(details) <= 500

    The event does not say whether the activity is malicious. That is
    the policy's decision.
    """

    step: int
    host: str
    local_ip: str
    local_port: Optional[int] = None
    remote_ip: Optional[str] = None
    remote_port: Optional[int] = None
    details: str = ""
    pid: Optional[int] = None

    def __post_init__(self) -> None:
        if not isinstance(self.step, int) or self.step < 0:
            raise ValueError("step must be an integer >= 0")
        if not isinstance(self.host, str) or not self.host:
            raise ValueError("host must be a non-empty string")
        _check_ip(self.local_ip, "local_ip")
        if self.remote_ip is not None:
            _check_ip(self.remote_ip, "remote_ip")
        _check_port(self.local_port, "local_port")
        _check_port(self.remote_port, "remote_port")
        if not isinstance(self.details, str) or len(self.details) > MAX_DETAILS:
            raise ValueError(f"details must be a string of at most {MAX_DETAILS} characters")
        if self.pid is not None and (
            isinstance(self.pid, bool) or not isinstance(self.pid, int) or self.pid < 0
        ):
            raise ValueError("pid must be a non-negative integer")