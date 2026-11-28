import { useEffect, useRef } from "react";
import {
  HeartPulse, Phone, PhoneOff, Mic, MicOff,
  CalendarCheck, CalendarX, Stethoscope,
  Activity, MessageSquare, Clock, CalendarDays,
  ShieldCheck, Radio, Bot, UserRound,
} from "lucide-react";

import { useVoiceCall } from "./hooks/useVoiceCall";
import { useDashboard } from "./hooks/useDashboard";
import "./App.css";

function formatTime(time: string) {
  const [h, m] = time.split(":").map(Number);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h >= 12 ? "PM" : "AM"}`;
}

function App() {
  const voice = useVoiceCall();
  const data = useDashboard();
  const transcriptEnd = useRef<HTMLDivElement>(null);

  const connected = voice.status === "connected";
  const busy = ["connecting", "disconnecting"].includes(voice.status);

  const duration =
    `${String(Math.floor(voice.seconds / 60)).padStart(2, "0")}:` +
    `${String(voice.seconds % 60).padStart(2, "0")}`;

  useEffect(() => {
    transcriptEnd.current?.scrollIntoView({
      behavior: "smooth",
      block: "nearest",
    });
  }, [voice.messages]);

  return (
    <div className="app">
      <audio ref={voice.audioRef} autoPlay />

      <header className="header">
        <div className="brand">
          <div className="logo"><HeartPulse size={27} /></div>
          <div>
            <h1>careline<span>.</span></h1>
            <p>Voice-powered patient care</p>
          </div>
        </div>

        <div className="header-right">
          <div className="demo-label">CLINIC WORKSPACE</div>
          <div className={`connection ${data.online ? "online" : "offline"}`}>
            <span className="status-dot" />
            {data.online ? "System online" : "Backend offline"}
          </div>
        </div>
      </header>

      <main>
        <section className="welcome">
          <div>
            <div className="eyebrow">CARELlNE / OVERVIEW</div>
            <h2>Clinic dashboard</h2>
            <p>Manage appointments through natural conversations.</p>
          </div>
          <div className="secure">
            <ShieldCheck size={16} /> Phone-confirmed bookings
          </div>
        </section>

        <section className="stats">
          {[
            { label: "Clinic doctors", value: data.doctors.length, Icon: Stethoscope },
            { label: "Active bookings", value: data.stats.booked, Icon: CalendarCheck },
            { label: "Cancelled", value: data.stats.cancelled, Icon: CalendarX },
            { label: "Total appointments", value: data.stats.total, Icon: Activity },
          ].map(({ label, value, Icon }) => (
            <article className="stat" key={label}>
              <div className="stat-icon"><Icon size={20} /></div>
              <div>
                <p>{label}</p>
                <strong>{data.online ? value : "—"}</strong>
              </div>
            </article>
          ))}
        </section>

        <section className="call-grid">
          <article className="panel voice-panel">
            <div className="panel-heading">
              <div>
                <h3><Radio size={19} /> AI voice assistant</h3>
                <p>Real-time appointment assistance</p>
              </div>
              <span className="tag">VOICE AI</span>
            </div>

            <div className="voice-center">
              <div className={`orb ${voice.speaking ? "speaking" : ""} ${connected ? "active" : ""}`}>
                <div className="orb-inner">
                  <div className="wave">
                    {Array.from({ length: 13 }, (_, i) => (
                      <span key={i} style={{
                        height: `${15 + Math.sin(i * 1.6) ** 2 * 38}px`,
                        animationDelay: `${i * 0.09}s`,
                      }} />
                    ))}
                  </div>
                </div>
              </div>

              <h3>
                {voice.speaking ? "Careline is speaking" :
                 connected ? "Listening to you" :
                 busy ? "Connecting..." : "Ready to assist"}
              </h3>

              <p>{connected ? "Your conversation is live" : "Start a voice appointment session"}</p>
              <div className="timer"><Clock size={16} /> {duration}</div>
            </div>

            <div className="call-controls">
              {connected ? (
                <>
                  <button className={`secondary-button ${voice.muted ? "muted" : ""}`}
                    onClick={voice.toggleMute}>
                    {voice.muted ? <MicOff size={20} /> : <Mic size={20} />}
                    {voice.muted ? "Unmute" : "Mute"}
                  </button>
                  <button className="end-button" onClick={voice.endCall}>
                    <PhoneOff size={19} /> End call
                  </button>
                </>
              ) : (
                <button className="start-button"
                  onClick={voice.startCall} disabled={busy}>
                  <Phone size={19} />
                  {busy ? "Please wait..." : "Start voice call"}
                </button>
              )}
            </div>

            {voice.error && <div className="error">{voice.error}</div>}
            <p className="footnote">Microphone permission is required.</p>
          </article>

          <article className="panel transcript-panel">
            <div className="panel-heading">
              <div>
                <h3><MessageSquare size={19} /> Live transcript</h3>
                <p>Conversation in real time</p>
              </div>
              <span className="tag">{connected ? "LIVE" : "STANDBY"}</span>
            </div>

            <div className="messages" aria-live="polite">
              {voice.messages.length === 0 && (
                <div className="empty">
                  <MessageSquare size={35} />
                  <h4>No conversation yet</h4>
                  <p>Start a call to see the conversation here.</p>
                </div>
              )}

              {voice.messages.map((message) => (
                <div className={`message ${message.role}`} key={message.id}>
                  <div className="message-meta">
                    {message.role === "assistant" ? <Bot size={15} /> : <UserRound size={15} />}
                    <strong>{message.role === "assistant" ? "Careline AI" : "Patient"}</strong>
                    <span>{message.time}</span>
                  </div>
                  <div className="bubble">{message.text}</div>
                </div>
              ))}

              {voice.speaking && (
                <div className="typing">Careline is speaking...</div>
              )}
              <div ref={transcriptEnd} />
            </div>
          </article>
        </section>

        <section className="panel availability">
          <div className="panel-heading">
            <div>
              <h3><CalendarDays size={19} /> Doctor availability</h3>
              <p>Available slots update automatically after bookings.</p>
            </div>
            <span className="tag">LIVE SCHEDULE</span>
          </div>

          <div className="filters">
            <label>
              Select doctor
              <select value={data.doctor}
                onChange={(e) => data.setDoctor(e.target.value)}>
                {data.doctors.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} — {d.specialty}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Appointment date
              <input type="date" value={data.date}
                onChange={(e) => data.setDate(e.target.value)} />
            </label>
          </div>

          <div className="slots-heading">
            <span>Available time slots</span>
            <span>{data.slots.length} available</span>
          </div>

          {data.availabilityError ? (
            <p className="error">{data.availabilityError}</p>
          ) : data.slots.length ? (
            <div className="slots">
              {data.slots.map((slot) => (
                <div className="slot" key={slot}>
                  <span className="status-dot" />
                  {formatTime(slot)}
                </div>
              ))}
            </div>
          ) : <p className="footnote">No available slots for this date.</p>}
        </section>

        <section className="panel appointments">
          <div className="panel-heading">
            <div>
              <h3><CalendarCheck size={19} /> Recent appointments</h3>
              <p>Automatically synchronized with the clinic database.</p>
            </div>
            <span className="tag">AUTO SYNC</span>
          </div>

          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Booking ID</th>
                  <th>Doctor</th>
                  <th>Date</th>
                  <th>Time</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {data.appointments.map((a) => (
                  <tr key={a.id}>
                    <td className="booking-id">CL-{String(a.id).padStart(4, "0")}</td>
                    <td><strong>{a.doctor}</strong><small>{a.specialty}</small></td>
                    <td>{a.date}</td>
                    <td>{formatTime(a.time)}</td>
                    <td><span className={`appointment-status ${a.status}`}>{a.status}</span></td>
                  </tr>
                ))}
                {data.appointments.length === 0 && (
                  <tr><td colSpan={5}>No appointments yet.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <footer>
          <span><HeartPulse size={15} /> Careline — AI appointment assistant</span>
          <span>Pipecat · Gemini · ElevenLabs</span>
        </footer>
      </main>
    </div>
  );
}

export default App;
