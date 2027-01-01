from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.errors import AppError
from backend.memory import PendingFollowups, SessionCounter
from tests.backend.fakes import plan


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def gone(store, followup_id):
    with pytest.raises(AppError) as error:
        store.take(followup_id)
    return error.value.code == "followup_gone"


def test_a_followup_can_be_taken_once():
    store = PendingFollowups()
    key = store.add("Why?", plan(), "SELECT 1")
    assert store.question(key) == "Why?"
    assert store.take(key).sql == "SELECT 1"
    assert gone(store, key)
    assert gone(store, "unknown")


def test_a_followup_expires_after_thirty_minutes():
    clock = Clock()
    store = PendingFollowups(clock=clock)
    early, late = (store.add("q", plan(), "s") for _ in range(2))
    clock.now = 30 * 60 - 1
    store.take(early)
    clock.now = 30 * 60
    assert gone(store, late)


def test_putting_back_keeps_the_first_expiry():
    clock = Clock()
    store = PendingFollowups(clock=clock)
    key = store.add("q", plan(), "s")
    clock.now = 29 * 60
    store.put_back(key, store.take(key))
    clock.now = 30 * 60
    assert gone(store, key)


def test_only_the_newest_two_hundred_are_kept():
    store = PendingFollowups()
    keys = [store.add("q", plan(), "s") for _ in range(201)]
    assert gone(store, keys[0])
    store.take(keys[1])
    store.take(keys[200])


def test_two_clicks_at_once_run_it_once():
    store = PendingFollowups()
    key = store.add("q", plan(), "s")

    def click(_):
        try:
            return bool(store.take(key))
        except AppError:
            return False

    with ThreadPoolExecutor(16) as pool:
        assert sum(pool.map(click, range(200))) == 1


def test_session_limit_holds_under_threads():
    counter = SessionCounter(limit=30)

    def ask(_):
        try:
            counter.count("s")
            return True
        except AppError as error:
            assert error.code == "session_limit"
            return False

    with ThreadPoolExecutor(16) as pool:
        assert sum(pool.map(ask, range(200))) == 30
    counter.count("another")


def test_session_memory_is_bounded_and_drops_the_idle_one():
    counter = SessionCounter(limit=1, max_sessions=2)
    counter.count("busy")
    counter.count("idle")
    for name in ("busy", "new", "busy"):  # a refused question still counts as use
        try:
            counter.count(name)
        except AppError:
            assert name == "busy"
    assert len(counter._counts) == 2
    counter.count("idle")
