"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import models  # noqa: F401 - importing registers the table metadata
from app.db import Base, engine
from app.api.investigations import router as investigations_router
from app.api.runs import router as runs_router
from app.api.governance import router as governance_router
from app.api.refine import router as refine_router
from app.api.recurrence import router as recurrence_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create the initial schema when the local API starts."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="RCA Workbench API",
    version="0.1.0",
    description="API for the Root Cause Analysis workbench.",
    lifespan=lifespan,
)
app.include_router(runs_router)
app.include_router(investigations_router)
app.include_router(governance_router)
app.include_router(refine_router)
app.include_router(recurrence_router)


@app.exception_handler(HTTPException)
async def api_error(_: Request, exc: HTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict) and "code" in exc.detail:
        error = exc.detail
    else:
        error = {"code": "request_error", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content={"error": error}, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"error": {"code": "validation_error", "message": "Request data was not valid."}})


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    """Check database liveness without making an AI provider request."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
    return {"status": "ok", "database": "ok"}
