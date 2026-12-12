"""How many pytest workers the CI runner can really feed (PR 16)."""

import pytest

from scripts.test_workers import workers


@pytest.mark.parametrize(
    ("cpus", "quota", "expected"),
    [
        (16, None, 16),  # no limit: one per CPU
        (16, 2.0, 2),  # a container limited to two CPUs on a big host
        (16, 1.5, 2),  # a fraction rounds up
        (2, 8.0, 2),  # the quota never raises it above the CPUs we may use
        (4, 0.5, 1),
        (1, None, 1),
    ],
)
def test_workers_follow_the_cpus_we_may_use(cpus, quota, expected):
    assert workers(cpus, quota) == expected
