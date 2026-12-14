"""Create the FastAPI application and its basic health routes."""

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import configure_logging
from app.db.session import get_db
from app.api.router import api_router

configure_logging()
app = FastAPI(title="Reconly API", version="0.1.0")
app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Report that the API process is running."""

    return {"status": "ok"}


@app.get("/ready", tags=["health"])
def readiness(db: Session = Depends(get_db)) -> dict[str, str]:
    """Check that the API can reach PostgreSQL before serving requests."""

    db.execute(text("SELECT 1"))
    return {"status": "ready"}
