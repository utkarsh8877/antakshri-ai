import React, { useEffect, useRef, useState } from "react";
import { PlayerIcon, StopIcon } from "./Icons.jsx";

const MAX_SECONDS = 28;

export default function MicRecorder({ disabled, onStart, onStop, onAudioReady, isBusy }) {
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [micError, setMicError] = useState("");
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);

  useEffect(() => {
    return () => {
      clearInterval(timerRef.current);
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
      }
    };
  }, []);

  async function startRecording() {
    setMicError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        if (blob.size > 0) onAudioReady(blob);
      };

      recorder.start();
      onStart?.();
      setRecording(true);
      setElapsed(0);
      timerRef.current = setInterval(() => {
        setElapsed((prev) => {
          if (prev >= MAX_SECONDS - 1) {
            stopRecording();
            return MAX_SECONDS;
          }
          return prev + 1;
        });
      }, 1000);
    } catch {
      setMicError("The mic is blocked. Allow it in your browser, or type a line below.");
    }
  }

  function stopRecording() {
    clearInterval(timerRef.current);
    setRecording(false);
    onStop?.();
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
  }

  function toggle() {
    if (isBusy) return;
    if (recording) stopRecording(); // even if the turn has just ended
    else if (!disabled) startRecording();
  }

  const label = isBusy ? "Listening..." : recording ? "Tap to finish" : disabled ? "Wait for your turn" : "Tap to sing";
  return (
    <div className="mic">
      <button
        type="button"
        onClick={toggle}
        disabled={(disabled && !recording) || isBusy}
        className={recording ? "live" : ""}
        style={{ "--sung": `${(elapsed / MAX_SECONDS) * 100}%` }}
        aria-label={label}
      >
        {recording ? <StopIcon /> : <PlayerIcon avatar="🎤" />}
      </button>
      <strong>{label}</strong>
      {recording && <small>{MAX_SECONDS - elapsed}s left</small>}
      {micError && <p role="alert">{micError}</p>}
    </div>
  );
}
