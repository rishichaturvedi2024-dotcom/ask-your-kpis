"""Error codes from contracts/api.md, with messages that are ready to show."""

from typing import Literal

ErrorCode = Literal[
    "invalid_question",
    "unsafe_sql",
    "bad_model_output",
    "model_down",
    "not_configured",
    "rate_limited",
    "session_limit",
    "db_down",
    "followup_gone",
]

ERRORS: dict[ErrorCode, tuple[int, str]] = {
    "invalid_question": (422, "Type a question of 1 to 500 characters."),
    "unsafe_sql": (
        422,
        "The model wrote a query that is not allowed, so it was not run. Try rewording the "
        "question.",
    ),
    "bad_model_output": (
        502,
        "The model did not return a usable answer. Try again, or name the metric and the month.",
    ),
    "model_down": (503, "The model is not responding. Start it, then ask again."),
    "not_configured": (
        503,
        "No usable model is set up. Check the LLM settings in .env and that the model is "
        "installed.",
    ),
    "rate_limited": (429, "The model provider is asking for a pause. Wait a minute and try again."),
    "session_limit": (
        429,
        "This session has used all its questions. Open the page in a new tab to ask more.",
    ),
    "db_down": (503, "The database is not responding. Start MySQL, then ask again."),
    "followup_gone": (410, "This follow-up has already run or has expired. Ask a new question."),
}


class AppError(Exception):
    """A failure the browser is told about. Carries no internal detail."""

    def __init__(
        self,
        code: ErrorCode,
        *,
        message: str | None = None,
        question: str | None = None,
        status: int | None = None,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.status = status or ERRORS[code][0]
        self.message = message or ERRORS[code][1]
        self.question = question


class Rejected(Exception):
    """Model output we refuse. The reason goes back to the model once, never to the browser."""

    code: ErrorCode = "bad_model_output"

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class UnsafeSql(Rejected):
    code: ErrorCode = "unsafe_sql"
