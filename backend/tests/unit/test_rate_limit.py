import pytest

from app.core.rate_limit import RateLimiter


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_allows_up_to_the_limit_per_key_then_says_how_long_to_wait():
    clock = Clock()
    limiter = RateLimiter(3, 60, clock)
    assert [limiter.hit("alice") for _ in range(3)] == [None, None, None]
    clock.now += 20
    assert limiter.hit("alice") == 40          # the oldest hit leaves the window 40 seconds from now
    assert limiter.hit("bob") is None          # every key has its own window


def test_the_window_slides_and_refused_requests_do_not_count():
    clock = Clock()
    limiter = RateLimiter(2, 60, clock)
    limiter.hit("alice")
    clock.now += 30
    limiter.hit("alice")
    for _ in range(5):
        assert limiter.hit("alice") is not None   # hammering doesn't push the reopening further away
    clock.now += 30                               # the first hit is now 60 seconds old
    assert limiter.hit("alice") is None
    assert limiter.hit("alice") == 30


def test_waits_are_whole_seconds_and_at_least_one():
    clock = Clock()
    limiter = RateLimiter(1, 60, clock)
    limiter.hit("alice")
    clock.now += 59.6
    assert limiter.hit("alice") == 1


def test_idle_keys_are_forgotten_once_there_are_many():
    clock = Clock()
    limiter = RateLimiter(1, 60, clock)
    for n in range(1000):
        limiter.hit(f"user{n}")
    clock.now += 61
    limiter.hit("fresh")
    assert set(limiter.hits) == {"fresh"}


@pytest.mark.parametrize(("limit", "window"), [(0, 60), (1, 0)])
def test_nonsense_settings_are_refused(limit, window):
    with pytest.raises(ValueError):
        RateLimiter(limit, window)
