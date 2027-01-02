"""HTTP routes, the same for the app on this computer and for the online demo."""

import logging
import traceback
from os import PathLike, stat_result
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.contracts import Answer, AskRequest, DataName, Health, RunRequest
from backend.errors import AppError
from backend.service import Service

log = logging.getLogger("ask_your_kpis")

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
LOCAL_HOSTS = {"localhost", "127.0.0.1"}
MAX_BODY = 16_000  # a question is at most 500 characters
# The page loads nothing from anywhere else, and no other site may frame it.
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
        "img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; "
        "frame-ancestors 'none'"
    ),
    "Cross-Origin-Opener-Policy": "same-origin",
    "Permissions-Policy": "camera=(), geolocation=(), microphone=()",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}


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


class SafeReplies:
    """Adds the security headers to every reply, and turns away a body that is far too long."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        async def send_safely(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    headers[name] = value
                if scope["path"].startswith("/api/"):
                    headers["Cache-Control"] = "no-store"
            await send(message)

        headers = dict(scope["headers"])
        length = headers.get(b"content-length", b"0")
        # A body of unknown length is refused too: browsers always say how long a question is.
        # Python will not read a number of thousands of digits, so those are turned away first.
        fits = length.isdigit() and len(length) < 10 and int(length) <= MAX_BODY
        if not fits or b"transfer-encoding" in headers:
            too_long = _error(AppError("invalid_question", status=413))
            await too_long(scope, receive, send_safely)
            return
        await self._app(scope, receive, send_safely)


class PageFiles(StaticFiles):
    """Serves the built page. Browsers may keep its assets, whose names change with each build.

    The page itself is always sent anew: a host may give every file the same date, and then a
    browser takes its old copy for the current one.
    """

    def file_response(
        self, full_path: PathLike, stat_result: stat_result, scope: Scope, status_code: int = 200
    ) -> Response:
        if Path(full_path).parent.name == "assets":
            return super().file_response(full_path, stat_result, scope, status_code)
        page = FileResponse(full_path, status_code=status_code, stat_result=stat_result)
        del page.headers["etag"], page.headers["last-modified"]
        page.headers["cache-control"] = "no-store"
        return page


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


def create_app(
    service: Service, dist: Path = DIST, *, local_only: bool = True, shop: Service | None = None
) -> FastAPI:
    """`service` answers from the made-up data, and `shop` from the real shop's."""

    def answering(data: DataName) -> Service:
        if data == "sample":
            return service
        if shop is None:  # never answer from the other data instead
            raise AppError("invalid_question", status=404, message="This data is not loaded here.")
        return shop

    app = FastAPI(title="Ask Your KPIs", docs_url=None, redoc_url=None, openapi_url=None)
    if local_only:
        app.add_middleware(LocalHostOnly)
    app.add_middleware(SafeReplies)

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
            return answering(body.data).ask(body.question, body.session_id)
        except AppError as error:
            error.question = body.question
            raise
        except Exception as error:
            raise _unexpected(error, body.question) from None

    @app.post("/api/followups/{followup_id}/run")
    def run_followup(followup_id: str, body: RunRequest) -> Answer:
        question = None
        try:
            question = answering(body.data).followup_question(followup_id)
            return answering(body.data).run_followup(followup_id, body.session_id)
        except AppError as error:
            error.question = question
            raise
        except Exception as error:
            raise _unexpected(error, question) from None

    @app.get("/api/health")
    def health(data: DataName = "sample") -> Health:
        try:
            return answering(data).health()
        except AppError:
            raise
        except Exception as error:
            raise _unexpected(error, None) from None

    if dist.is_dir():
        app.mount("/", PageFiles(directory=dist, html=True), name="frontend")
    return app


def log_to_console() -> None:
    if not log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
        log.addHandler(handler)
    log.setLevel(logging.INFO)
