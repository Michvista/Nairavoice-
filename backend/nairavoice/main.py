"""FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from nairavoice import __version__
from nairavoice.api import (
    routes_auth,
    routes_money,
    routes_notes,
    routes_safety,
    routes_voice,
    routes_webhooks,
)
from nairavoice.api.presenters import money
from nairavoice.api.schemas import ErrorOut, SpeechOut
from nairavoice.bank.flutterwave import FlutterwaveClient
from nairavoice.bank.seed import seed_sandbox
from nairavoice.config import Settings, get_settings
from nairavoice.db import Database
from nairavoice.demo import reset_demo, seed_demo_user
from nairavoice.errors import DomainError
from nairavoice.notes import load_note_model
from nairavoice.prompts import say, use_drafts
from nairavoice.speech import build_speech_provider

log = logging.getLogger("nairavoice")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    use_drafts(settings.use_draft_prompts)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db = Database(settings.database_url)
        if settings.database_url.startswith("sqlite"):
            # Local development and tests. PostgreSQL uses Alembic migrations.
            db.create_all()
        if settings.seed_sandbox:
            with db.session() as session:
                seed_sandbox(session)
                # A fresh demo account on every start, however the last visitor left it.
                if not seed_demo_user(session, settings):
                    reset_demo(session, settings)
        app.state.db = db
        app.state.settings = settings
        app.state.speech = build_speech_provider(settings)
        app.state.notes = load_note_model(settings.note_model_path)
        app.state.flutterwave = FlutterwaveClient(
            settings.flutterwave_secret_key, settings.flutterwave_base_url
        )
        yield
        db.engine.dispose()

    app = FastAPI(
        title="NairaVoice API",
        version=__version__,
        description=(
            "Voice first money assistant for blind and low vision Nigerians. "
            "Sandbox bank only. All money values are whole kobo."
        ),
        lifespan=lifespan,
    )

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, error: DomainError) -> JSONResponse:
        lang = getattr(request.state, "language", "en")
        params = {k: v for k, v in error.params.items() if not k.endswith("_kobo")}

        for key, value in error.params.items():
            if key.endswith("_kobo"):
                params[key.removesuffix("_kobo")] = money(int(value))
        try:
            speech = say(lang, error.prompt, **params)
        except (KeyError, IndexError):
            speech = say(lang, "not_understood")
        body = ErrorOut(code=error.code, speech=SpeechOut.of(speech))
        return JSONResponse(status_code=error.status_code, content=body.model_dump())

    @app.get("/healthz", tags=["ops"])
    def health(request: Request) -> dict[str, object]:
        """Also tells clients how to behave: typed input under the mock provider."""
        return {
            "status": "ok",
            "version": __version__,
            "speech_provider": settings.speech_provider.value,
            "note_model": getattr(request.app.state, "notes", None) is not None,
            "draft_prompts": settings.use_draft_prompts,
        }

    for module in (
        routes_auth,
        routes_voice,
        routes_money,
        routes_safety,
        routes_notes,
        routes_webhooks,
    ):
        app.include_router(module.router)
    if settings.web_dir:
        mount_web_app(app, Path(settings.web_dir))
    return app


def mount_web_app(app: FastAPI, root: Path) -> None:
    """Serve the single page web app, with index.html for client side routes."""
    if not (root / "index.html").is_file():
        log.warning("web app not found at %s; serving the API only", root)
        return
    index = root / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def web(path: str) -> FileResponse:
        if path.startswith(("v1/", "docs", "openapi.json", "healthz")):
            raise HTTPException(status_code=404)
        candidate = (root / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(root.resolve()):
            return FileResponse(candidate)
        return FileResponse(index)
