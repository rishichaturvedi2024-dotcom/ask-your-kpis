"""The two things kept in memory: questions per session and pending follow-ups."""

import secrets
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from backend.contracts import SqlPlan
from backend.errors import AppError


class SessionCounter:
    """Counts questions per session. Keeps the most recently used sessions only."""

    def __init__(self, limit: int, max_sessions: int = 1000) -> None:
        self._limit = limit
        self._max_sessions = max_sessions
        self._counts: OrderedDict[str, int] = OrderedDict()
        self._lock = threading.Lock()

    def count(self, session_id: str) -> None:
        """Use one question, or raise session_limit."""
        with self._lock:
            used = self._counts.pop(session_id, 0)
            self._counts[session_id] = min(used + 1, self._limit)
            if len(self._counts) > self._max_sessions:
                self._counts.popitem(last=False)
        if used >= self._limit:
            raise AppError("session_limit")


@dataclass(frozen=True)
class Pending:
    question: str
    plan: SqlPlan
    sql: str
    expires_at: float
    rows: list[dict[str, Any]] | None = None  # what the query returned, once it has run


class Followups(Protocol):
    def add(self, question: str, plan: SqlPlan, sql: str) -> str:
        """Offer a checked follow-up and return its id."""

    def question(self, followup_id: str) -> str | None:
        """The question behind an id, without using it up."""

    def take(self, followup_id: str) -> Pending:
        """What to run, or AppError followup_gone."""

    def put_back(self, followup_id: str, item: Pending) -> None:
        """Keep an item that could not finish."""


class PendingFollowups:
    """Checked follow-ups waiting for a click. Each can be taken once."""

    def __init__(
        self,
        max_items: int = 200,
        ttl_seconds: float = 30 * 60,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_items = max_items
        self._ttl = ttl_seconds
        self._clock = clock
        self._items: OrderedDict[str, Pending] = OrderedDict()
        self._lock = threading.Lock()

    def add(self, question: str, plan: SqlPlan, sql: str) -> str:
        followup_id = secrets.token_urlsafe(16)
        self.put_back(followup_id, Pending(question, plan, sql, self._clock() + self._ttl))
        return followup_id

    def put_back(self, followup_id: str, item: Pending) -> None:
        """Keep an item that could not finish, with its first expiry."""
        with self._lock:
            now = self._clock()
            for key in [key for key, held in self._items.items() if held.expires_at <= now]:
                del self._items[key]
            self._items[followup_id] = item
            while len(self._items) > self._max_items:
                self._items.popitem(last=False)

    def question(self, followup_id: str) -> str | None:
        """The question behind an id, without using it up."""
        with self._lock:
            item = self._items.get(followup_id)
        return item.question if item else None

    def take(self, followup_id: str) -> Pending:
        with self._lock:
            item = self._items.pop(followup_id, None)
        if item is None or item.expires_at <= self._clock():
            raise AppError("followup_gone")
        return item
