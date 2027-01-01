"""What the service needs from a model and a database, whoever provides them.

The app on this computer uses backend/llm.py and backend/database.py. The online demo uses
backend/rules.py and backend/embedded.py, and never loads the model or MySQL libraries.
"""

from typing import Any, Literal, Protocol, TypeVar

from pydantic import BaseModel

from backend.contracts import Usage
from backend.errors import Rejected

T = TypeVar("T", bound=BaseModel)
ModelStatus = Literal["ok", "down", "not_configured"]


class BadModelOutput(Rejected):
    """The model answered, but not with the JSON we asked for. The tokens still count."""

    def __init__(self, reason: str, usage: Usage) -> None:
        super().__init__(reason)
        self.usage = usage


class LLMClient(Protocol):
    def complete_json(
        self, system: str, user: str, schema: type[T], max_tokens: int
    ) -> tuple[T, Usage]:
        """One call, no retry. Raises BadModelOutput, or AppError when there is no answer."""

    def status(self) -> ModelStatus:
        """Whether the configured model can be reached. Costs no tokens."""


class Database(Protocol):
    def run_query(self, sql: str) -> list[dict[str, Any]]:
        """Run SQL that sql_guard returned."""

    def fetch_measures(self, first: str, last: str, region: str | None) -> list[dict[str, Any]]:
        """Every measure from `first` to `last`: one row per month and region, with a `period`."""

    def months_covered(self) -> tuple[str, str] | None:
        """First and last month held, or None when the table is empty."""
