from fastapi import APIRouter
from datetime import datetime
from zoneinfo import ZoneInfo

from app.db import get_db
from app.tools import appointments as appt

router = APIRouter(prefix="/api", tags=["Dashboard"])


@router.get("/doctors")
async def doctors():
    return await appt.list_doctors()


@router.get("/availability")
async def availability(doctor: str, date: str):
    return await appt.check_availability(doctor, date)


@router.get("/appointments")
async def appointments():
    async with get_db() as db:
        cursor = await db.execute("""
            SELECT
                a.id,
                d.name AS doctor,
                d.specialty,
                a.appt_date AS date,
                a.appt_time AS time,
                a.status
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            ORDER BY a.id DESC
        """)

        rows = await cursor.fetchall()

    return {
        "success": True,
        "appointments": [dict(row) for row in rows]
    }


@router.get("/dashboard")
async def dashboard():
    async with get_db() as db:
        cursor = await db.execute("""
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(
                    CASE WHEN status = 'booked'
                    THEN 1 ELSE 0 END
                ), 0) AS booked,
                COALESCE(SUM(
                    CASE WHEN status = 'cancelled'
                    THEN 1 ELSE 0 END
                ), 0) AS cancelled
            FROM appointments
        """)

        stats = dict(await cursor.fetchone())

        cursor = await db.execute(
            "SELECT COUNT(*) AS count FROM doctors"
        )

        doctor_count = (await cursor.fetchone())["count"]

    return {
        "success": True,
        "doctors": doctor_count,
        "appointments": stats,
        "clinic_time": datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).isoformat()
    }
