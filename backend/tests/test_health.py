"""Unit test for the API liveness handler."""

from app.main import health


def test_health_handler_reports_api_is_running() -> None:
    assert health() == {"status": "ok"}
