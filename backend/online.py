"""The online demo: the same app without MySQL, without a model and without any secret.

Anyone may open it, so it must cost nothing to answer. Fixed rules write the plan and the
hypothesis, and the rows are inside the app: the made-up ones and the real shop's. Everything
after that is the same code.
Run it here with: uv run uvicorn backend.online:app --host 127.0.0.1 --port 8001
"""

from backend.datasets import SAMPLE, SHOP, Dataset
from backend.embedded import EmbeddedDatabase, shop_database
from backend.memory import SessionCounter
from backend.rules import NAME, CarriedFollowups, RulesModel
from backend.service import Service
from backend.web import create_app, log_to_console

# A session costs nothing here. The limit only keeps a script from looping in one.
SESSION_LIMIT = 200


def build_service(dataset: Dataset = SAMPLE, sessions: SessionCounter | None = None) -> Service:
    database = shop_database() if dataset is SHOP else EmbeddedDatabase()
    months = database.months_covered()
    return Service(
        RulesModel(months),
        database,
        session_limit=SESSION_LIMIT,
        model_name=NAME,
        writer="rules",
        followups=CarriedFollowups(months),
        dataset=dataset,
        sessions=sessions,
    )


log_to_console()
_sessions = SessionCounter(SESSION_LIMIT)  # one for a visitor, whichever data they ask about
app = create_app(
    build_service(sessions=_sessions),
    local_only=False,
    shop=build_service(SHOP, _sessions),
)
