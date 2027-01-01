"""The app on this computer. Run with: uv run uvicorn backend.main:app --host 127.0.0.1"""

from backend.database import MySqlDatabase
from backend.llm import OpenAICompatibleClient
from backend.service import Service
from backend.settings import Settings, load_settings
from backend.web import create_app, log_to_console


def build_service(settings: Settings) -> Service:
    return Service(
        OpenAICompatibleClient(settings),
        MySqlDatabase(settings),
        max_tokens=settings.llm_max_tokens,
        session_limit=settings.session_request_limit,
        model_name=settings.llm_model,
    )


log_to_console()
app = create_app(build_service(load_settings()))
