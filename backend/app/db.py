import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite
from dotenv import load_dotenv

load_dotenv()

_raw = os.getenv("DATABASE_PATH", "careline.db")
DB_PATH = _raw if os.path.isabs(_raw) else str(Path(__file__).resolve().parent.parent / _raw)

SCHEMA = """
CREATE TABLE IF NOT EXISTS doctors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    specialty TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_name TEXT NOT NULL,
    patient_phone TEXT NOT NULL,
    doctor_id INTEGER NOT NULL REFERENCES doctors(id),
    appt_date TEXT NOT NULL,
    appt_time TEXT NOT NULL,
    reason TEXT,
    status TEXT NOT NULL DEFAULT 'booked' CHECK (status IN ('booked', 'cancelled')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uniq_active_slot
    ON appointments (doctor_id, appt_date, appt_time)
    WHERE status = 'booked';

CREATE INDEX IF NOT EXISTS idx_appt_phone ON appointments (patient_phone);
"""

DOCTORS = [
    ("Dr. Priya Sharma", "General Physician"),
    ("Dr. Arjun Mehta", "Cardiologist"),
    ("Dr. Ananya Rao", "Dermatologist"),
    ("Dr. Rohan Iyer", "Pediatrician"),
    ("Dr. Meera Nair", "Orthopedist"),
]


@asynccontextmanager
async def get_db():
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    await db.execute("PRAGMA foreign_keys = ON")
    try:
        yield db
    finally:
        await db.close()


async def init_db() -> None:
    async with get_db() as db:
        await db.executescript(SCHEMA)
        cur = await db.execute("SELECT COUNT(*) AS n FROM doctors")
        row = await cur.fetchone()
        if row["n"] == 0:
            await db.executemany(
                "INSERT INTO doctors (name, specialty) VALUES (?, ?)", DOCTORS
            )
        await db.commit()
