from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest_asyncio

from app import db
from app.tools import appointments as appt
from app.voice_tools import Toolbox

IST = ZoneInfo("Asia/Kolkata")
PHONE = "98765 43210"


def future_weekday():
    d = datetime.now(IST).date() + timedelta(days=3)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d.isoformat()


@pytest_asyncio.fixture(autouse=True)
async def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "gate.db"))
    await db.init_db()


def book_args(confirmed=False, final=False):
    return {
        "patient_name": "Asha Rao",
        "patient_phone": PHONE,
        "doctor": "Priya",
        "date": future_weekday(),
        "time": "10:00",
        "reason": "checkup",
        "phone_confirmed": confirmed,
        "booking_confirmed": final,
    }


def caller():
    tb = Toolbox()
    tb.hear("My name is Asha Rao")
    tb.hear("My phone number is 98765 43210")
    return tb


async def test_book_needs_readback_then_new_user_turn():
    tb = caller()

    r = await tb.book_appointment(book_args())
    assert r["confirmation_required"]
    assert r["phone_to_read_back"] == "9 8 7 6 5 4 3 2 1 0"

    assert (await appt.find_appointments(PHONE))["appointments"] == []

    r = await tb.book_appointment(book_args(True))
    assert r["confirmation_required"]

    tb.hear("yes")
    r = await tb.book_appointment(book_args(True))
    assert r["booking_confirmation_required"]

    tb.hear("yes, confirm")
    r = await tb.book_appointment(book_args(True, True))
    assert r["success"]


async def test_confirmed_flag_on_first_call_is_not_trusted():
    tb = caller()
    r = await tb.book_appointment(book_args(True, True))
    assert r.get("confirmation_required")


async def test_cancel_is_gated():
    tb = caller()

    b = await appt.book_appointment(
        "Asha Rao", PHONE, "Priya",
        future_weekday(), "11:00", "x"
    )

    args = {
        "appointment_id": b["appointment_id"],
        "patient_phone": PHONE,
        "phone_confirmed": False,
    }

    assert (await tb.cancel_appointment(args)).get(
        "confirmation_required"
    )

    tb.hear("yes")
    args["phone_confirmed"] = True

    assert (await tb.cancel_appointment(args))["success"]


async def test_invalid_phone_rejected():
    tb = caller()
    a = book_args(True)
    a["patient_phone"] = "123"
    assert not (await tb.book_appointment(a))["success"]


async def test_non_affirmative_reply_blocks():
    tb = caller()

    await tb.book_appointment(book_args())

    tb.hear("no, that's wrong")

    r = await tb.book_appointment(book_args(True))
    assert r.get("confirmation_required")

    tb.hear("yes that's correct")

    r = await tb.book_appointment(book_args(True))
    assert r.get("booking_confirmation_required")

    tb.hear("yes, confirm")

    assert (await tb.book_appointment(
        book_args(True, True)
    ))["success"]


async def test_missing_patient_name_rejected():
    tb = caller()
    a = book_args()
    a["patient_name"] = ""

    assert not (await tb.book_appointment(a))["success"]


async def test_fabricated_patient_name_rejected():
    tb = caller()
    a = book_args(True, True)
    a["patient_name"] = "John Doe"

    assert not (await tb.book_appointment(a))["success"]
    assert (await appt.find_appointments(PHONE))["appointments"] == []


async def test_name_not_spoken_rejected():
    tb = Toolbox()
    tb.hear("My phone number is 98765 43210")

    assert not (await tb.book_appointment(
        book_args(True, True)
    ))["success"]


async def test_final_confirmation_required():
    tb = caller()

    await tb.book_appointment(book_args())

    tb.hear("yes")

    r = await tb.book_appointment(book_args(True))
    assert r["booking_confirmation_required"]

    assert (await appt.find_appointments(PHONE))["appointments"] == []


async def test_same_turn_final_confirmation_rejected():
    tb = caller()

    await tb.book_appointment(book_args())

    tb.hear("yes")

    await tb.book_appointment(book_args(True))

    r = await tb.book_appointment(book_args(True, True))

    assert r["booking_confirmation_required"]


async def test_changed_details_require_confirmation():
    tb = caller()

    await tb.book_appointment(book_args())

    tb.hear("yes")

    await tb.book_appointment(book_args(True))

    tb.hear("yes, confirm")

    a = book_args(True, True)
    a["time"] = "11:30"

    r = await tb.book_appointment(a)

    assert r["booking_confirmation_required"]
    assert (await appt.find_appointments(PHONE))["appointments"] == []


async def test_final_rejection_blocks_booking():
    tb = caller()

    await tb.book_appointment(book_args())

    tb.hear("yes")

    await tb.book_appointment(book_args(True))

    tb.hear("no, do not book")

    r = await tb.book_appointment(book_args(True, True))

    assert not r["success"]
    assert (await appt.find_appointments(PHONE))["appointments"] == []
