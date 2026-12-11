"""Set up readable application logs."""

import logging

from app.core.config import settings


def configure_logging() -> None:
    """Set one consistent log format for the API process."""

    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
