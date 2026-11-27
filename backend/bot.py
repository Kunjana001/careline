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
        aiohttp_session=session,
        api_key=os.environ["ELEVENLABS_API_KEY"],
    )

    llm = GoogleLLMService(
        api_key=os.environ["GOOGLE_API_KEY"],
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        system_instruction=SYSTEM_PROMPT,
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
