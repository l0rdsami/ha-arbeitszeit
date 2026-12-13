import pytest

from scripts.ci_workers import workers


@pytest.mark.parametrize(
    ("cpus", "quota", "expected"),
    [
        (16, None, 16),
        (16, 2.0, 2),
        (16, 1.5, 2),
        (2, 8.0, 2),
        (4, 0.5, 1),
        (1, None, 1),
    ],
)
def test_workers_follow_the_cpus_we_may_use(cpus, quota, expected):
    assert workers(cpus, quota) == expected
