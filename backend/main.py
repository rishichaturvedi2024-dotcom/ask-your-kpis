"""The app on this computer. Run with: uv run uvicorn backend.main:app --host 127.0.0.1"""

from backend.database import MySqlDatabase
from backend.datasets import SAMPLE, SHOP, Dataset
from backend.embedded import shop_database
from backend.llm import OpenAICompatibleClient
from backend.memory import SessionCounter
from backend.ports import Database
from backend.service import Service
from backend.settings import Settings, load_settings
from backend.web import create_app, log_to_console


def build_service(
    settings: Settings,
    database: Database | None = None,
    dataset: Dataset = SAMPLE,
    sessions: SessionCounter | None = None,
) -> Service:
    return Service(
        OpenAICompatibleClient(settings),
        database or MySqlDatabase(settings),
        max_tokens=settings.llm_max_tokens,
        session_limit=settings.session_request_limit,
        model_name=settings.llm_model,
        dataset=dataset,
        sessions=sessions,
    )


log_to_console()
_settings = load_settings()
# One limit for a visitor, whichever data they ask about.
_sessions = SessionCounter(_settings.session_request_limit)
app = create_app(
    build_service(_settings, sessions=_sessions),
    # The real shop's totals ship with the app, so MySQL and its login stay as they are.
    shop=build_service(_settings, shop_database(), SHOP, _sessions),
)
