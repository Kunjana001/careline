from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
import pytest_asyncio

from app import db
from app.tools import appointments as appt

IST = ZoneInfo("Asia/Kolkata")
PHONE = "+91 98765 43210"


def future_weekday(days_ahead: int = 3) -> str:
    d = datetime.now(IST).date() + timedelta(days=days_ahead)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d.isoformat()


def future_saturday() -> str:
    d = datetime.now(IST).date() + timedelta(days=3)
    while d.weekday() != 5:
        d += timedelta(days=1)
    return d.isoformat()


@pytest_asyncio.fixture(autouse=True)
async def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    await db.init_db()


async def book(time="10:00", doctor="Priya", date=None):
    return await appt.book_appointment(
        "Asha Rao", PHONE, doctor, date or future_weekday(), time, "checkup"
    )


async def test_book_success():
    r = await book()
    assert r["success"] and r["doctor"] == "Dr. Priya Sharma"


async def test_double_booking_blocked():
    assert (await book())["success"]
    r = await book()
    assert not r["success"] and "already booked" in r["error"]


async def test_availability_excludes_booked_slot():
    await book("10:00")
    r = await appt.check_availability("Priya", future_weekday())
    assert "10:00" not in r["available_slots"]
    assert "10:30" in r["available_slots"]
    assert "13:00" not in r["available_slots"]


async def test_cancel_frees_slot():
    b = await book()
    c = await appt.cancel_appointment(b["appointment_id"], PHONE)
    assert c["success"]
    assert (await book())["success"]


async def test_cancel_wrong_phone_rejected():
    b = await book()
    r = await appt.cancel_appointment(b["appointment_id"], "9999999999")
    assert not r["success"]


async def test_reschedule():
    b = await book("10:00")
    r = await appt.reschedule_appointment(
        b["appointment_id"], PHONE, future_weekday(), "11:00"
    )
    assert r["success"] and r["new"]["time"] == "11:00"
    found = await appt.find_appointments(PHONE)
    assert len(found["appointments"]) == 1


async def test_reschedule_into_taken_slot_fails():
    await book("10:00")
    b2 = await book("11:00")
    r = await appt.reschedule_appointment(
        b2["appointment_id"], PHONE, future_weekday(), "10:00"
    )
    assert not r["success"]


async def test_weekend_and_past_rejected():
    assert not (await book(date=future_saturday()))["success"]
    assert not (await book(date="2020-01-06"))["success"]


async def test_invalid_time_rejected():
    assert not (await book("13:00"))["success"]
    assert not (await book("10:15"))["success"]


async def test_ambiguous_and_unknown_doctor():
    assert not (await book(doctor="Dr."))["success"]
    assert not (await book(doctor="Zorro"))["success"]
    r = await appt.list_doctors("cardio")
    assert len(r["doctors"]) == 1
