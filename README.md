# Careline — Voice AI Doctor Appointment Assistant

Careline is a full-stack, real-time voice AI assistant that
allows patients to check doctor availability, book appointments,
cancel bookings, and manage appointments through natural
voice conversations.

Built for the NexovAI SDE Internship screening assignment.

## Features

- Real-time, bidirectional voice communication using WebRTC.
- ElevenLabs speech-to-text and text-to-speech.
- Gemini-powered conversational intelligence.
- Pipecat function calling for appointment management.
- Doctor availability and specialty-based discovery.
- Phone number validation and verbal confirmation.
- Patient name collection and final booking confirmation.
- Prevention of conflicting appointment bookings.
- Persistent SQLite appointment storage.
- Responsive React dashboard.
- Live conversation transcripts.
- Microphone mute, unmute, and call duration tracking.
- Automatically synchronized appointment statistics and slots.
- 22 automated backend tests.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| UI Icons | Lucide React |
| Backend | Python, FastAPI |
| Voice Framework | Pipecat |
| Communication | SmallWebRTC |
| Speech Recognition | ElevenLabs STT |
| Language Model | Google Gemini 3.5 Flash Lite |
| Speech Synthesis | ElevenLabs TTS |
| Voice Activity Detection | Silero VAD |
| Database | SQLite, aiosqlite |
| Testing | pytest |
| Package Management | uv, npm |

## System Architecture

```mermaid
flowchart TD
    A[Patient Microphone] --> B[WebRTC Transport]
    B --> C[ElevenLabs STT]
    C --> D[Gemini LLM]
    D --> E[Pipecat Function Tools]
    E <--> F[SQLite Database]
    E --> D
    D --> G[ElevenLabs TTS]
    G --> H[Patient Speaker]
    F --> I[FastAPI Dashboard APIs]
    I --> J[React Dashboard]
    B <--> J
```

## How the Voice Pipeline Works

When a patient starts a call, the browser establishes a
WebRTC connection with the Pipecat voice server. Incoming
audio is processed using voice activity detection and
ElevenLabs speech recognition.

The resulting transcript is passed to Gemini, which
understands the patient's request and invokes the
appropriate appointment-management function when needed.

Before booking, the assistant collects the patient's name,
appointment preferences, reason for visiting, and phone
number. The phone number is read back for confirmation,
followed by a final appointment summary.

The backend validates the request and updates SQLite.
ElevenLabs converts the assistant's response into speech,
which is streamed back to the patient.

The React dashboard retrieves appointment data through
FastAPI and refreshes the displayed information every
two seconds.

## Available Function Tools

| Tool | Purpose |
|---|---|
| list_doctors | Discover doctors and specialties |
| check_doctor_availability | Retrieve available appointment slots |
| book_appointment | Create a confirmed appointment |
| find_appointments | Retrieve appointments using a phone number |
| cancel_appointment | Cancel an existing appointment |
| reschedule_appointment | Change an appointment date or time |

## Project Structure

```text
careline/
├── backend/
│   ├── app/
│   │   ├── tools/
│   │   │   └── appointments.py
│   │   ├── dashboard.py
│   │   ├── db.py
│   │   ├── main.py
│   │   ├── phone_utils.py
│   │   └── voice_tools.py
│   ├── tests/
│   ├── bot.py
│   ├── seed.py
│   ├── pyproject.toml
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── hooks/
│   │   ├── utils/
│   │   ├── App.tsx
│   │   └── App.css
│   ├── package.json
│   └── vite.config.ts
└── README.md
```

## Local Setup

### Prerequisites

- Python 3.12
- uv package manager
- Node.js and npm
- Google Gemini API key
- ElevenLabs API key
- ElevenLabs API-accessible voice ID
- Browser with microphone access

### 1. Clone the repository

```bash
git clone https://github.com/Kunjana001/careline.git
cd careline
```

### 2. Configure the backend

```bash
cd backend
uv sync
cp .env.example .env
```

Configure the following variables in backend/.env:

```env
GOOGLE_API_KEY=your_google_api_key
ELEVENLABS_API_KEY=your_elevenlabs_api_key
ELEVENLABS_VOICE_ID=your_voice_id
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_PATH=careline.db
```

Initialize the database:

```bash
uv run python seed.py
```

### 3. Start the dashboard API

In terminal 1, from the backend directory:

```bash
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 4. Start the voice server

In terminal 2, from the backend directory:

```bash
uv run python bot.py -t webrtc --port 7861
```

### 5. Start the frontend

In terminal 3, from the frontend directory:

```bash
npm install
npm run dev
```

Open http://localhost:5173 and allow microphone access.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/doctors | List clinic doctors |
| GET | /api/availability | Retrieve available slots |
| GET | /api/appointments | Retrieve appointment records |
| GET | /api/dashboard | Retrieve dashboard statistics |
| POST | /api/offer | Establish WebRTC connection on voice server |

The Vite development proxy routes dashboard requests to
port 8000 and voice requests to port 7861.

## Testing

Run the automated backend tests:

```bash
cd backend
uv run pytest -q
```

Build the frontend:

```bash
cd frontend
npm run build
```

## Security and Privacy

- API credentials are stored in environment variables.
- Private environment files and local databases are excluded
  from version control.
- Appointment mutations require phone confirmation.
- Bookings require an additional confirmation step.
- Dashboard APIs omit patient names, phone numbers, and
  medical reasons.

## Limitations

- This is a local demonstration using mock clinic data.
- Spoken phone confirmation is not identity authentication.
- Dashboard synchronization uses two-second polling.
- Voice recognition accuracy depends on audio quality.
- External AI services require valid API credentials.
- The waveform represents assistant speaking activity rather
  than measured audio amplitude.
- Production deployment would require additional security,
  privacy, authentication, and operational safeguards.
- Careline is an appointment assistant, not a medical
  diagnosis or emergency-response service.

## Author

Developed as part of the NexovAI internship screening assignment.
