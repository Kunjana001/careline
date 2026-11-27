"""Appointment tools. Each returns a JSON-serialisable dict with a 'success' key."""
import sqlite3
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.db import get_db

IST = ZoneInfo("Asia/Kolkata")

# 30-minute slots, 09:00-16:30, lunch (13:00-14:00) excluded
SLOT_TIMES = [
    f"{h:02d}:{m:02d}" for h in range(9, 17) for m in (0, 30) if h != 13
]


def _fail(msg: str, **extra) -> dict:
    return {"success": False, "error": msg, **extra}


def _clean_phone(phone: str) -> str | None:
    digits = "".join(c for c in (phone or "") if c.isdigit())
    return digits[-10:] if len(digits) >= 10 else None


def _validate_slot(date_str: str, time_str: str):
    """Return (date_iso, time_hhmm, error)."""
    try:
        d = date.fromisoformat(date_str)
    except (ValueError, TypeError):
        return None, None, "Date must be in YYYY-MM-DD format."
    try:
        t = datetime.strptime(time_str, "%H:%M").time()
    except (ValueError, TypeError):
        return None, None, "Time must be in 24-hour HH:MM format."
    if d.weekday() >= 5:
        return None, None, "The clinic is closed on weekends. Please pick a weekday."
    hhmm = t.strftime("%H:%M")
    if hhmm not in SLOT_TIMES:
        return None, None, (
            "Appointments run every 30 minutes from 09:00 to 16:30, "
            "except 13:00-14:00 for lunch."
        )
    if datetime.combine(d, t, tzinfo=IST) <= datetime.now(IST):
        return None, None, "That time has already passed."
    return d.isoformat(), hhmm, None


async def _find_doctors(db, query: str) -> list:
    key = (query or "").strip().lower().replace("dr.", "").replace("dr ", "").strip()
    if not key:
        return []
    if key.isdigit():
        cur = await db.execute("SELECT * FROM doctors WHERE id = ?", (int(key),))
    else:
        like = f"%{key}%"
        cur = await db.execute(
            "SELECT * FROM doctors WHERE lower(name) LIKE ? OR lower(specialty) LIKE ? ORDER BY id",
            (like, like),
        )
    return await cur.fetchall()


async def _resolve_doctor(db, query: str):
    """Return (doctor_row, error_dict)."""
    matches = await _find_doctors(db, query)
    if not matches:
        return None, _fail(f"No doctor found matching '{query}'.")
    if len(matches) > 1:
        names = [f"{m['name']} ({m['specialty']})" for m in matches]
        return None, _fail("Multiple doctors match. Ask the patient which one.", options=names)
    return matches[0], None


async def list_doctors(specialty: str | None = None) -> dict:
    async with get_db() as db:
        if specialty:
            like = f"%{specialty.strip().lower()}%"
            cur = await db.execute(
                "SELECT id, name, specialty FROM doctors "
                "WHERE lower(specialty) LIKE ? OR lower(name) LIKE ? ORDER BY id",
                (like, like),
            )
        else:
            cur = await db.execute("SELECT id, name, specialty FROM doctors ORDER BY id")
        rows = await cur.fetchall()
    return {"success": True, "doctors": [dict(r) for r in rows]}


async def check_availability(doctor: str, date_str: str) -> dict:
    try:
        d = date.fromisoformat(date_str)
    except (ValueError, TypeError):
        return _fail("Date must be in YYYY-MM-DD format.")
    if d.weekday() >= 5:
        return _fail("The clinic is closed on weekends.")
    async with get_db() as db:
        doc, err = await _resolve_doctor(db, doctor)
        if err:
            return err
        cur = await db.execute(
            "SELECT appt_time FROM appointments "
            "WHERE doctor_id = ? AND appt_date = ? AND status = 'booked'",
            (doc["id"], d.isoformat()),
        )
        taken = {r["appt_time"] for r in await cur.fetchall()}
    now = datetime.now(IST)
    free = [
        s for s in SLOT_TIMES
        if s not in taken
        and datetime.combine(d, datetime.strptime(s, "%H:%M").time(), tzinfo=IST) > now
    ]
    return {
        "success": True,
        "doctor": doc["name"],
        "specialty": doc["specialty"],
        "date": d.isoformat(),
        "available_slots": free,
    }


async def book_appointment(
    patient_name: str,
    patient_phone: str,
    doctor: str,
    date_str: str,
    time_str: str,
    reason: str = "",
) -> dict:
    if not (patient_name or "").strip():
        return _fail("Patient name is required.")
    phone = _clean_phone(patient_phone)
    if not phone:
        return _fail("A valid 10-digit phone number is required.")
    d, t, err = _validate_slot(date_str, time_str)
    if err:
        return _fail(err)
    async with get_db() as db:
        doc, derr = await _resolve_doctor(db, doctor)
        if derr:
            return derr
        try:
            cur = await db.execute(
                "INSERT INTO appointments "
                "(patient_name, patient_phone, doctor_id, appt_date, appt_time, reason) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (patient_name.strip(), phone, doc["id"], d, t, reason.strip()),
            )
            await db.commit()
        except sqlite3.IntegrityError:
            return _fail("That slot is already booked. Offer another time.")
        appt_id = cur.lastrowid
    return {
        "success": True,
        "appointment_id": appt_id,
        "patient_name": patient_name.strip(),
        "doctor": doc["name"],
        "specialty": doc["specialty"],
        "date": d,
        "time": t,
        "reason": reason.strip(),
    }


async def find_appointments(patient_phone: str) -> dict:
    phone = _clean_phone(patient_phone)
    if not phone:
        return _fail("A valid 10-digit phone number is required.")
    today = datetime.now(IST).date().isoformat()
    async with get_db() as db:
        cur = await db.execute(
            "SELECT a.id AS appointment_id, a.patient_name, d.name AS doctor, "
            "d.specialty, a.appt_date AS date, a.appt_time AS time, a.reason "
            "FROM appointments a JOIN doctors d ON d.id = a.doctor_id "
            "WHERE a.patient_phone = ? AND a.status = 'booked' AND a.appt_date >= ? "
            "ORDER BY a.appt_date, a.appt_time",
            (phone, today),
        )
        rows = await cur.fetchall()
    return {"success": True, "appointments": [dict(r) for r in rows]}


async def cancel_appointment(appointment_id: int, patient_phone: str) -> dict:
    phone = _clean_phone(patient_phone)
    if not phone:
        return _fail("A valid 10-digit phone number is required.")
    async with get_db() as db:
        cur = await db.execute(
            "SELECT a.*, d.name AS doctor FROM appointments a "
            "JOIN doctors d ON d.id = a.doctor_id "
            "WHERE a.id = ? AND a.patient_phone = ? AND a.status = 'booked'",
            (appointment_id, phone),
        )
        row = await cur.fetchone()
        if not row:
            return _fail("No active appointment found with that ID and phone number.")
        await db.execute(
            "UPDATE appointments SET status = 'cancelled' WHERE id = ?", (appointment_id,)
        )
        await db.commit()
    return {
        "success": True,
        "appointment_id": appointment_id,
        "cancelled": {"doctor": row["doctor"], "date": row["appt_date"], "time": row["appt_time"]},
    }


async def reschedule_appointment(
    appointment_id: int, patient_phone: str, new_date: str, new_time: str
) -> dict:
    phone = _clean_phone(patient_phone)
    if not phone:
        return _fail("A valid 10-digit phone number is required.")
    d, t, err = _validate_slot(new_date, new_time)
    if err:
        return _fail(err)
    async with get_db() as db:
        cur = await db.execute(
            "SELECT a.*, d.name AS doctor FROM appointments a "
            "JOIN doctors d ON d.id = a.doctor_id "
            "WHERE a.id = ? AND a.patient_phone = ? AND a.status = 'booked'",
            (appointment_id, phone),
        )
        row = await cur.fetchone()
        if not row:
            return _fail("No active appointment found with that ID and phone number.")
        try:
            await db.execute(
                "UPDATE appointments SET appt_date = ?, appt_time = ? WHERE id = ?",
                (d, t, appointment_id),
            )
            await db.commit()
        except sqlite3.IntegrityError:
            return _fail("That new slot is already booked. Offer another time.")
    return {
        "success": True,
        "appointment_id": appointment_id,
        "doctor": row["doctor"],
        "old": {"date": row["appt_date"], "time": row["appt_time"]},
        "new": {"date": d, "time": t},
    }
