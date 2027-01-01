"""HTTP routes. Run with: uv run uvicorn backend.main:app --host 127.0.0.1"""

import logging
import traceback
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

from backend.contracts import Answer, AskRequest, Health, RunRequest
from backend.database import MySqlDatabase
from backend.errors import AppError
from backend.llm import OpenAICompatibleClient
from backend.service import Service
from backend.settings import Settings, load_settings

log = logging.getLogger("ask_your_kpis")

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
LOCAL_HOSTS = {"localhost", "127.0.0.1"}


def _error(error: AppError) -> JSONResponse:
    # Half of an emoji is valid JSON but not valid UTF-8, so it goes back as a question mark.
    question = error.question and error.question.encode("utf-8", "replace").decode("utf-8")
    return JSONResponse(
        {"code": error.code, "message": error.message, "question": question},
        status_code=error.status,
    )


class LocalHostOnly:
    """Refuses other Host names, so a web page cannot reach the app through DNS rebinding."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket"):
            hosts = [value for name, value in scope["headers"] if name == b"host"]
            name, _, port = hosts[0].decode("latin-1").partition(":") if hosts else ("", "", "")
            local = name.lower() in LOCAL_HOSTS and (not port or port.isdecimal())
            if len(hosts) != 1 or not local:
                refusal = AppError(
                    "invalid_question", status=400, message="Open the app at http://localhost."
                )
                await _error(refusal)(scope, receive, send)
                return
        await self._app(scope, receive, send)


def _unexpected(error: Exception, question: str | None) -> AppError:
    # Where and what type, never the message: it could quote the question or a setting.
    frame = traceback.extract_tb(error.__traceback__)[-1]
    log.error("unexpected %s at %s:%s", type(error).__name__, Path(frame.filename).name,
              frame.lineno)  # fmt: skip
    return AppError(
        "bad_model_output",
        message="Something went wrong while answering. Try again.",
        question=question,
    )


def build_service(settings: Settings) -> Service:
    return Service(
        OpenAICompatibleClient(settings),
        MySqlDatabase(settings),
        max_tokens=settings.llm_max_tokens,
        session_limit=settings.session_request_limit,
        model_name=settings.llm_model,
    )


def create_app(service: Service, dist: Path = DIST) -> FastAPI:
    app = FastAPI(title="Ask Your KPIs", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(LocalHostOnly)

    @app.exception_handler(AppError)
    def on_app_error(_: Request, error: AppError) -> JSONResponse:
        log.info("request failed code=%s", error.code)
        return _error(error)

    @app.exception_handler(RequestValidationError)
    def on_invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        body = error.body if isinstance(error.body, dict) else {}
        question = body.get("question")
        about_question = any("question" in item["loc"] for item in error.errors())
        return _error(
            AppError(
                "invalid_question",
                message=None
                if about_question
                else "The request was not understood. Reload the page and try again.",
                question=question if isinstance(question, str) else None,
            )
        )

    @app.exception_handler(HTTPException)
    def on_http_error(_: Request, error: HTTPException) -> JSONResponse:
        # Unknown address, wrong method or unreadable body. The contract has no code for these.
        return _error(
            AppError(
                "invalid_question",
                status=error.status_code,
                message="The request was not understood. Reload the page and try again.",
            )
        )

    @app.post("/api/ask")
    def ask(body: AskRequest) -> Answer:
        try:
            return service.ask(body.question, body.session_id)
        except AppError as error:
            error.question = body.question
            raise
        except Exception as error:
            raise _unexpected(error, body.question) from None

    @app.post("/api/followups/{followup_id}/run")
    def run_followup(followup_id: str, body: RunRequest) -> Answer:
        question = service.followup_question(followup_id)
        try:
            return service.run_followup(followup_id, body.session_id)
        except AppError as error:
            error.question = question
            raise
        except Exception as error:
            raise _unexpected(error, question) from None

    @app.get("/api/health")
    def health() -> Health:
        try:
            return service.health()
        except Exception as error:
            raise _unexpected(error, None) from None

    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


def _log_to_console() -> None:
    if not log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
        log.addHandler(handler)
    log.setLevel(logging.INFO)


_log_to_console()
app = create_app(build_service(load_settings()))
