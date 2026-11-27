import os
from dotenv import load_dotenv

load_dotenv()

from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport  # noqa
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection  # noqa
from pipecat.audio.vad.silero import SileroVADAnalyzer  # noqa
from pipecat.services.google.llm import GoogleLLMService  # noqa
from pipecat.services.elevenlabs.tts import ElevenLabsTTSService  # noqa
import pipecat.services.elevenlabs.stt as el_stt  # noqa

print("Imports OK")
print("ElevenLabs STT classes:", [n for n in dir(el_stt) if "STT" in n])
for key in ("GOOGLE_API_KEY", "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID"):
    print(key, "set" if os.getenv(key) else "MISSING")
