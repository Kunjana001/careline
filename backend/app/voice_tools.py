"""Voice-facing tool layer: Gemini tool schemas, handlers, and the
spoken phone-confirmation gate for book / cancel / reschedule."""
import re

from loguru import logger
from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.frames.frames import TranscriptionFrame
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.services.llm_service import FunctionCallParams

from app.tools import appointments as appt
from app.phone_utils import (
    normalize_phone,
    normalize_transcript,
    spoken_phone,
)

MUTATING = {"book_appointment", "cancel_appointment", "reschedule_appointment"}

_PHONE = {
    "type": "string",
    "description": "Patient's phone number exactly as the patient said it.",
}
_CONFIRMED = {
    "type": "boolean",
    "description": (
        "True ONLY after you read the phone number back digit by digit and the "
        "patient said yes. Otherwise false."
    ),
}


def build_tools_schema() -> ToolsSchema:
    return ToolsSchema(
        standard_tools=[
            FunctionSchema(
                name="list_doctors",
                description="List the clinic's doctors, optionally filtered by specialty.",
                properties={
                    "specialty": {"type": "string", "description": "e.g. cardiologist. Optional."}
                },
                required=[],
            ),
            FunctionSchema(
                name="check_doctor_availability",
                description="Get open appointment slots for a doctor on a date. Always call this before offering times.",
                properties={
                    "doctor": {"type": "string", "description": "Doctor name or specialty."},
                    "date": {"type": "string", "description": "Date as YYYY-MM-DD."},
                },
                required=["doctor", "date"],
            ),
            FunctionSchema(
                name="book_appointment",
                description="Book only with a caller-provided name, confirmed phone number and explicit final appointment approval.",
                properties={
                    "patient_name": {"type": "string", "description": "Patient's full name."},
                    "patient_phone": _PHONE,
                    "doctor": {"type": "string", "description": "Doctor name or specialty."},
                    "date": {"type": "string", "description": "Date as YYYY-MM-DD."},
                    "time": {"type": "string", "description": "24-hour time HH:MM, e.g. 14:30."},
                    "reason": {"type": "string", "description": "Short reason for the visit."},
                    "phone_confirmed": _CONFIRMED,
                    "booking_confirmed": {
                        "type": "boolean",
                        "description": "True only after the caller approves the complete appointment summary."
                    },
                },
                required=["patient_name", "patient_phone", "doctor", "date", "time", "phone_confirmed", "booking_confirmed"],
            ),
            FunctionSchema(
                name="find_appointments",
                description="Find the patient's upcoming appointments by phone number.",
                properties={"patient_phone": _PHONE},
                required=["patient_phone"],
            ),
            FunctionSchema(
                name="cancel_appointment",
                description="Cancel an appointment. Needs a confirmed phone number.",
                properties={
                    "appointment_id": {"type": "integer", "description": "ID from find_appointments."},
                    "patient_phone": _PHONE,
                    "phone_confirmed": _CONFIRMED,
                },
                required=["appointment_id", "patient_phone", "phone_confirmed"],
            ),
            FunctionSchema(
                name="reschedule_appointment",
                description="Move an appointment to a new date and time. Needs a confirmed phone number.",
                properties={
                    "appointment_id": {"type": "integer", "description": "ID from find_appointments."},
                    "patient_phone": _PHONE,
                    "new_date": {"type": "string", "description": "New date as YYYY-MM-DD."},
                    "new_time": {"type": "string", "description": "New 24-hour time HH:MM."},
                    "phone_confirmed": _CONFIRMED,
                },
                required=["appointment_id", "patient_phone", "new_date", "new_time", "phone_confirmed"],
            ),
        ]
    )


class UserTurnCounter(FrameProcessor):
    """Counts final user transcripts so the gate can tell the patient spoke again."""

    def __init__(self, toolbox: "Toolbox", **kwargs):
        super().__init__(**kwargs)
        self._toolbox = toolbox

    async def process_frame(self, frame, direction: FrameDirection):
        await super().process_frame(frame, direction)
        if (
            isinstance(frame, TranscriptionFrame)
            and direction == FrameDirection.DOWNSTREAM
            and (frame.text or "").strip()
        ):
            self._toolbox.hear(frame.text)
        await self.push_frame(frame, direction)


_YES = re.compile(r"\b(yes|yeah|yep|yup|correct|right|exactly|confirm(ed)?|sure|ok(ay)?|haan|sahi)\b", re.I)
_NO = re.compile(r"\b(no|nope|nah|wrong|incorrect|not|nahi|change|repeat)\b", re.I)


def _affirms(text: str) -> bool:
    return bool(_YES.search(text or "")) and not _NO.search(text or "")


class Toolbox:
    """One instance per call/session. Holds confirmation state."""

    def __init__(self):
        self.user_turns = 0
        self.last_user_text = ""
        self.user_history = []
        self._booking_pending = {}
        self._pending: dict[tuple, int] = {}  # (action, phone) -> turn when read-back was requested
        self._ok: set[tuple] = set()          # confirmed (action, phone)

    def hear(self, text: str) -> None:
        self.user_turns += 1
        self.last_user_text = text or ""
        self.user_history.append(self.last_user_text)

    # ---- phone confirmation gate -------------------------------------
    def _gate(self, action: str, phone_raw: str, confirmed) -> dict | None:
        phone = normalize_phone(phone_raw)
        if not phone:
            return {"success": False, "error": "A valid 10-digit phone number is required. Ask the patient to repeat it."}
        key = (action, phone)
        if key in self._ok:
            return None
        started = self._pending.get(key)
        if (confirmed is True and started is not None
                and self.user_turns > started and _affirms(self.last_user_text)):
            self._ok.add(key)
            return None
        self._pending.setdefault(key, self.user_turns)
        return {
            "success": False,
            "confirmation_required": True,
            "phone_to_read_back": " ".join(phone),
            "phone_spoken_format": spoken_phone(phone),
            "instruction": (
                "Do not proceed yet. Speak phone_spoken_format exactly as provided. "
                "in groups, then ask 'Is that correct?'. Wait for their answer. "
                "Only if they say yes, call this tool again with phone_confirmed=true."
            ),
        }

    def _consume(self, action: str, phone_raw: str, result: dict) -> None:
        if result.get("success"):
            phone = normalize_phone(phone_raw)
            self._ok.discard((action, phone))
            self._pending.pop((action, phone), None)

    # ---- tools ---------------------------------------------------------
    async def list_doctors(self, a: dict) -> dict:
        return await appt.list_doctors(a.get("specialty"))

    async def check_availability(self, a: dict) -> dict:
        return await appt.check_availability(a.get("doctor", ""), a.get("date", ""))

    check_doctor_availability = check_availability  # name required by the assignment

    async def find_appointments(self, a: dict) -> dict:
        return await appt.find_appointments(a.get("patient_phone", ""))

    async def book_appointment(self, a: dict) -> dict:
        phone = normalize_phone(a.get("patient_phone", "")) or ""
        name = (a.get("patient_name") or "").strip()

        def normalize(value):
            return " ".join(re.findall(r"\w+", value.casefold()))

        spoken_name = normalize(name)

        if not spoken_name or not any(
            f" {spoken_name} " in f" {normalize(turn)} "
            for turn in self.user_history
        ):
            return {
                "success": False,
                "error": "Patient name has not been provided by the caller.",
                "instruction": "Ask the caller for their full name. Never invent a name."
            }

        blocked = self._gate("book", phone, a.get("phone_confirmed"))
        if blocked:
            return blocked
        signature = (
            normalize(name),
            appt._clean_phone(phone),
            a.get("doctor", "").strip().casefold(),
            a.get("date", ""),
            a.get("time", ""),
            a.get("reason", "").strip().casefold(),
        )

        started = self._booking_pending.get(signature)

        if (
            started is None
            or self.user_turns <= started
            or not _affirms(self.last_user_text)
            or a.get("booking_confirmed") is not True
        ):
            self._booking_pending = {
                signature: self.user_turns
            }
            return {
                "success": False,
                "booking_confirmation_required": True,
                "instruction": (
                    "Read back the patient name, doctor, date, time and reason. "
                    "Ask whether to confirm the appointment. Wait for a new "
                    "affirmative reply before calling with booking_confirmed=true."
                ),
            }

        result = await appt.book_appointment(
            name, phone, a.get("doctor", ""),
            a.get("date", ""), a.get("time", ""), a.get("reason", ""),
        )

        if result.get("success"):
            self._booking_pending.clear()
        self._consume("book", phone, result)
        return result

    async def cancel_appointment(self, a: dict) -> dict:
        phone = normalize_phone(a.get("patient_phone", "")) or ""
        blocked = self._gate("cancel", phone, a.get("phone_confirmed"))
        if blocked:
            return blocked
        try:
            appt_id = int(a.get("appointment_id"))
        except (TypeError, ValueError):
            return {"success": False, "error": "Invalid appointment ID. Use find_appointments first."}
        result = await appt.cancel_appointment(appt_id, phone)
        self._consume("cancel", phone, result)
        return result

    async def reschedule_appointment(self, a: dict) -> dict:
        phone = normalize_phone(a.get("patient_phone", "")) or ""
        blocked = self._gate("reschedule", phone, a.get("phone_confirmed"))
        if blocked:
            return blocked
        try:
            appt_id = int(a.get("appointment_id"))
        except (TypeError, ValueError):
            return {"success": False, "error": "Invalid appointment ID. Use find_appointments first."}
        result = await appt.reschedule_appointment(
            appt_id, phone, a.get("new_date", ""), a.get("new_time", "")
        )
        self._consume("reschedule", phone, result)
        return result

    # ---- Pipecat glue --------------------------------------------------
    def handler(self, name: str):
        fn = getattr(self, name)

        async def _handle(params: FunctionCallParams):
            logger.info(f"Tool call: {name} {params.arguments}")
            try:
                result = await fn(dict(params.arguments or {}))
            except Exception as exc:  # never crash the call on a tool error
                logger.exception(f"Tool {name} failed: {exc}")
                result = {"success": False, "error": "Internal error. Apologise and try again."}
            logger.info(f"Tool result: {name} -> {result}")
            await params.result_callback(result)

        return _handle

    def register(self, llm) -> None:
        for name in (
            "list_doctors", "check_doctor_availability", "find_appointments",
            "book_appointment", "cancel_appointment", "reschedule_appointment",
        ):
            llm.register_function(
                name, self.handler(name), cancel_on_interruption=name not in MUTATING
            )
