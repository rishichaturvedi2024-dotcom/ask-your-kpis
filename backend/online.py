"""The online demo: the same app without MySQL, without a model and without any secret.

Anyone may open it, so it must cost nothing to answer. Fixed rules write the plan and the
hypothesis, and the made-up rows are inside the app. Everything after that is the same code.
Run it here with: uv run uvicorn backend.online:app --host 127.0.0.1 --port 8001
"""

from backend.embedded import EmbeddedDatabase
from backend.rules import NAME, CarriedFollowups, RulesModel
from backend.service import Service
from backend.web import create_app, log_to_console

# A session costs nothing here. The limit only keeps a script from looping in one.
SESSION_LIMIT = 200


def build_service() -> Service:
    database = EmbeddedDatabase()
    months = database.months_covered()
    return Service(
        RulesModel(months),
        database,
        session_limit=SESSION_LIMIT,
        model_name=NAME,
        writer="rules",
        followups=CarriedFollowups(months),
    )


log_to_console()
app = create_app(build_service(), local_only=False)
