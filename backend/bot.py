from pipecat.transcriptions.language import Language
from datetime import datetime
from zoneinfo import ZoneInfo
import os
import aiohttp
from dotenv import load_dotenv
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineTask, PipelineParams
from pipecat.frames.frames import LLMRunFrame
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.services.elevenlabs.stt import ElevenLabsSTTService
from pipecat.services.elevenlabs.tts import ElevenLabsTTSService
from pipecat.services.google.llm import GoogleLLMService
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.transports.base_transport import TransportParams
from pipecat.runner.types import SmallWebRTCRunnerArguments

from app.voice_tools import Toolbox, UserTurnCounter, build_tools_schema

load_dotenv()

SYSTEM_PROMPT = """
You are Careline, a friendly doctor appointment assistant.
Help callers check doctor availability, book appointments,
and cancel appointments using the provided tools.

Ask for missing information naturally, one question at a time.
Identify callers only through their spoken phone number.
First call the booking or cancellation tool with phone_confirmed=false. When the tool requests confirmation, read the phone number back
digit by digit and wait for explicit confirmation.
Never invent doctors, availability or appointment IDs.
Only report successful bookings after the tool confirms success.
Keep spoken responses short and professional.
"""


async def bot(runner_args: SmallWebRTCRunnerArguments):
    async with aiohttp.ClientSession() as session:
        await run_bot(runner_args, session)


async def run_bot(runner_args, session):
    transport = SmallWebRTCTransport(
        webrtc_connection=runner_args.webrtc_connection,
        params=TransportParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
        ),
    )

    stt = ElevenLabsSTTService(
        params=ElevenLabsSTTService.InputParams(
            language=Language.EN,
            tag_audio_events=False,
        ),
        aiohttp_session=session,
        api_key=os.environ["ELEVENLABS_API_KEY"],
    )

    llm = GoogleLLMService(
        api_key=os.environ["GOOGLE_API_KEY"],
        model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        system_instruction=SYSTEM_PROMPT + '\nMANDATORY TIME PRONUNCIATION RULES:\n- Always speak appointment times in natural 12-hour English.\n- Never speak military time or raw 24-hour database values.\n- 09:00 must be spoken as nine A.M.\n- 09:30 must be spoken as nine thirty A.M.\n- 12:00 must be spoken as twelve P.M.\n- 14:00 must be spoken as two P.M.\n- 14:30 must be spoken as two thirty P.M.\n- 16:00 must be spoken as four P.M.\n- Never say fourteen hundred or two hundred for 2 PM.\n- Speak each appointment time only once.\n- Spell out spoken times in words for speech synthesis.\n- Continue using HH:MM 24-hour format internally\n  when calling appointment tools.\n' + '\nCONVERSATION QUALITY RULES:\n\n- The supplied clinic date and weekday are authoritative.\n- Never independently guess the current weekday.\n- Trust backend availability results.\n- Do not unnecessarily repeat previous responses.\n- Ignore unrelated background speech.\n- Ask for clarification when speech is unclear.\n- Ask one question at a time.\n- Offer at most three available slots at once.\n- Never invent patient information.\n- Read phone numbers as individual English digit words.\n- Speak slowly and clearly when confirming phone numbers.\n- Keep responses short, natural and professional.\n' + '\nPHONE NUMBER PRONUNCIATION RULES:\n\n- Treat phone numbers as individual digits, never as large numbers.\n- Normalize spoken English digit words into numeric digits.\n- A valid local phone number must contain exactly ten digits.\n- Read phone numbers aloud in two groups of five digits.\n- Pronounce each digit separately using English words.\n- Use commas between digits and a short pause between groups.\n- Never pronounce zero as the letter O.\n- Never pronounce a phone number as hundreds or thousands.\n- When a tool returns phone_spoken_format, speak it exactly.\n- If the number is unclear or incomplete, ask the caller to repeat it.\n- Wait for explicit confirmation before proceeding.\n' + "\nMANDATORY BOOKING RULES:\n\n1. Never invent patient names or phone numbers.\n2. Explicitly ask for the patient's full name.\n3. Collect the reason for the appointment.\n4. Ask for the preferred doctor, date and time.\n5. Always check availability before offering slots.\n6. Offer at most three available slots initially.\n7. Ask for the patient's phone number.\n8. Call book_appointment with phone_confirmed=false\n   and booking_confirmed=false.\n9. Read the phone number back digit by digit.\n10. Wait for the caller to confirm the phone number.\n11. Call book_appointment with phone_confirmed=true\n    and booking_confirmed=false.\n12. Summarize the patient name, doctor, date, time\n    and reason for the appointment.\n13. Ask for explicit final booking approval.\n14. Only after approval, call book_appointment with\n    phone_confirmed=true and booking_confirmed=true.\n15. Never claim success unless the tool returns success=true.\n16. Announce the appointment ID after successful booking.\n17. Follow all instructions returned by backend tools.\n18. Ask one question at a time.\n19. Speak naturally, concisely and professionally.\n20. Never provide medical diagnoses.\n21. For medical emergencies, recommend urgent medical care.\n\nUse the supplied current clinic date and time to interpret\ntoday, tomorrow, weekdays and relative dates.\n" + "\nCurrent clinic date and time (IST): " + datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%A, %d %B %Y, %I:%M %p IST"),
    )

    tts = ElevenLabsTTSService(
        api_key=os.environ["ELEVENLABS_API_KEY"],
        voice_id=os.environ["ELEVENLABS_VOICE_ID"],
    )

    toolbox = Toolbox()
    toolbox.register(llm)

    context = LLMContext(
        tools=build_tools_schema(),
        messages=[
            {
                "role": "user",
                "content": "Greet the caller and offer appointment assistance.",
            }
        ],
    )

    aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            vad_analyzer=SileroVADAnalyzer(),
        ),
    )

    pipeline = Pipeline([
        transport.input(),
        stt,
        UserTurnCounter(toolbox),
        aggregator.user(),
        llm,
        tts,
        transport.output(),
        aggregator.assistant(),
    ])

    task = PipelineTask(
        pipeline,
        params=PipelineParams(
            enable_metrics=True,
            enable_usage_metrics=True,
        ),
    )

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("Careline caller connected")
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        await task.cancel()

    runner = PipelineRunner(handle_sigint=False)
    await runner.run(task)


if __name__ == "__main__":
    from pipecat.runner.run import main
    main()
