"""Number of pytest-xdist workers for this machine.

Usage: pytest -n $(python scripts/ci_workers.py)

`-n auto` counts the host's CPUs, but a container may be limited to fewer by a
cgroup quota; sixteen workers on two CPUs take longer than two (measured: 103 s
against 65 s for this suite).
"""

from __future__ import annotations

import math
import os
from pathlib import Path


def workers(cpus: int, quota: float | None) -> int:
    """One worker per usable CPU: the CPUs we may run on, capped by the quota."""
    usable = cpus if quota is None else min(cpus, math.ceil(quota))
    return max(1, usable)


def cgroup_quota() -> float | None:
    """The CPU limit of the cgroup in CPUs (v2, then v1); None = unlimited."""
    try:
        limit, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        if limit != "max":
            return int(limit) / int(period)
    except OSError, ValueError:
        pass
    try:
        base = Path("/sys/fs/cgroup/cpu")
        limit = int((base / "cpu.cfs_quota_us").read_text())
        if limit > 0:
            return limit / int((base / "cpu.cfs_period_us").read_text())
    except OSError, ValueError:
        pass
    return None


def main() -> None:
    print(workers(len(os.sched_getaffinity(0)), cgroup_quota()))


if __name__ == "__main__":
    main()
