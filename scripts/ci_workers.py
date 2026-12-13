from __future__ import annotations

import math
import os
from pathlib import Path


def workers(cpus: int, quota: float | None) -> int:
    usable = cpus if quota is None else min(cpus, math.ceil(quota))
    return max(1, usable)


def cgroup_quota() -> float | None:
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
