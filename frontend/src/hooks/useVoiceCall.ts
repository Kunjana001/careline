import { useState, useRef, useEffect } from "react";
import { PipecatClient } from "@pipecat-ai/client-js";
import { SmallWebRTCTransport } from "@pipecat-ai/small-webrtc-transport";
import { formatTranscript } from "../utils/phone";

export interface Message {
  id: number;
  role: "assistant" | "user";
  text: string;
  time: string;
}

export function useVoiceCall() {
  const client = useRef<PipecatClient | null>(null);
  const audioRef = useRef<HTMLAudioElement>(null);
  const [status, setStatus] = useState("idle");
  const [messages, setMessages] = useState<Message[]>([]);
  const [muted, setMuted] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState("");
  const sequence = useRef(0);
  const botBuffer = useRef("");

  function addMessage(role: Message["role"], text: string) {
    if (!text.trim()) return;

    const message: Message = {
      id: ++sequence.current,
      role,
      text: formatTranscript(text.trim()),
      time: new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
      }),
    };

    setMessages((old) => [...old, message]);
  }

  function flushBot() {
    if (botBuffer.current.trim()) {
      addMessage("assistant", botBuffer.current);
      botBuffer.current = "";
    }
  }

  async function startCall() {
    if (client.current) return;

    setError("");
    setMessages([]);
    setSeconds(0);
    setMuted(false);
    setStatus("connecting");
    botBuffer.current = "";

    try {
      const instance = new PipecatClient({
        transport: new SmallWebRTCTransport(),
        enableMic: true,
        enableCam: false,
        callbacks: {
          onConnected: () => setStatus("connected"),

          onDisconnected: () => {
            flushBot();
            setStatus("idle");
            setSpeaking(false);
            client.current = null;
          },

          onBotStartedSpeaking: () => setSpeaking(true),

          onBotStoppedSpeaking: () => {
            setSpeaking(false);
            flushBot();
          },

          onUserTranscript: (data) => {
            if (data.final) {
              flushBot();
              addMessage("user", data.text);
            }
          },

          onBotTranscript: (data) => {
            botBuffer.current += data.text;
          },

          onTrackStarted: (track, participant) => {
            if (
              track.kind === "audio" &&
              !participant?.local &&
              audioRef.current
            ) {
              audioRef.current.srcObject =
                new MediaStream([track]);

              audioRef.current.play().catch(() => {});
            }
          },
        },
      });

      client.current = instance;

      await instance.connect({
        webrtcRequestParams: {
          endpoint: "/voice/api/offer",
        },
      });

      setStatus("connected");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));

      const failed = client.current;
      client.current = null;
      await failed?.disconnect().catch(() => {});

      setStatus("idle");
    }
  }

  async function endCall() {
    setStatus("disconnecting");

    try {
      await client.current?.disconnect();
    } catch {
      // Reset local state even if the connection is already closed.
    } finally {
      flushBot();
      client.current = null;
      setStatus("idle");
      setSpeaking(false);
      setMuted(false);

      if (audioRef.current) {
        audioRef.current.srcObject = null;
      }
    }
  }

  function toggleMute() {
    if (!client.current) return;
    const next = !muted;
    client.current.enableMic(!next);
    setMuted(next);
  }

  useEffect(() => {
    if (status !== "connected") return;

    const timer = window.setInterval(() => {
      setSeconds((s) => s + 1);
    }, 1000);

    return () => window.clearInterval(timer);
  }, [status]);

  useEffect(() => {
    return () => {
      void client.current?.disconnect().catch(() => {});
    };
  }, []);

  return {
    audioRef,
    status,
    messages,
    muted,
    speaking,
    seconds,
    error,
    startCall,
    endCall,
    toggleMute,
  };
}
