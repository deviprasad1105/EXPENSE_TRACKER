"""No reminder (notification or email) is sent for a day without expenses; only the in-app banner says so."""

import importlib.util
from datetime import datetime, timedelta

from .conftest import headers


def test_opening_notifications_adds_no_missed_day_reminders(client, db, make_user):
    asha = make_user("asha", expense=True)
    asha.approved_at = asha.created_at = datetime.now() - timedelta(days=10)
    db.commit()
    assert client.get("/api/notifications", headers=headers(asha)).json() == []
    assert client.get("/api/expenses/day-status", headers=headers(asha)).json()["has_entries"] is False


def test_the_reminder_job_is_gone():
    assert importlib.util.find_spec("app.services.reminders") is None
