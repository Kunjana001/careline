from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest_asyncio

from app import db
from app.tools import appointments as appt
from app.voice_tools import Toolbox

IST = ZoneInfo("Asia/Kolkata")
PHONE = "98765 43210"


def future_weekday() -> str:
    d = datetime.now(IST).date() + timedelta(days=3)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d.isoformat()


@pytest_asyncio.fixture(autouse=True)
async def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "gate.db"))
    await db.init_db()


def book_args(confirmed):
    return {
        "patient_name": "Asha Rao", "patient_phone": PHONE, "doctor": "Priya",
        "date": future_weekday(), "time": "10:00", "reason": "checkup",
        "phone_confirmed": confirmed,
    }


async def test_book_needs_readback_then_new_user_turn():
    tb = Toolbox()
    r1 = await tb.book_appointment(book_args(False))
    assert r1["confirmation_required"] and r1["phone_to_read_back"] == "9 8 7 6 5 4 3 2 1 0"
    assert (await appt.find_appointments(PHONE))["appointments"] == []

    # model claims confirmation in the same turn: still blocked
    r2 = await tb.book_appointment(book_args(True))
    assert r2["confirmation_required"]

    tb.hear("yes")  # patient says "yes"
    r3 = await tb.book_appointment(book_args(True))
    assert r3["success"]


async def test_confirmed_flag_on_first_call_is_not_trusted():
    tb = Toolbox()
    tb.user_turns = 5
    r = await tb.book_appointment(book_args(True))
    assert r.get("confirmation_required")


async def test_cancel_is_gated():
    tb = Toolbox()
    b = await appt.book_appointment("Asha Rao", PHONE, "Priya", future_weekday(), "11:00", "x")
    args = {"appointment_id": b["appointment_id"], "patient_phone": PHONE, "phone_confirmed": False}
    assert (await tb.cancel_appointment(args)).get("confirmation_required")
    tb.hear("yes")
    args["phone_confirmed"] = True
    assert (await tb.cancel_appointment(args))["success"]


async def test_invalid_phone_rejected():
    tb = Toolbox()
    a = book_args(True)
    a["patient_phone"] = "123"
    assert not (await tb.book_appointment(a))["success"]


async def test_non_affirmative_reply_blocks():
    tb = Toolbox()
    await tb.book_appointment(book_args(False))
    tb.hear("no, that's wrong")
    assert (await tb.book_appointment(book_args(True))).get("confirmation_required")
    tb.hear("yes that's correct")
    assert (await tb.book_appointment(book_args(True)))["success"]
