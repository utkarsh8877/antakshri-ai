import React, { useEffect, useRef, useState } from "react";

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
          if (prev >= 27) {
            stopRecording();
            return 28;
          }
          return prev + 1;
        });
      }, 1000);
    } catch {
      setMicError("Mic blocked! Allow microphone access or use the quick lyrics box below.");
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
    if (disabled || isBusy) return;
    if (recording) stopRecording();
    else startRecording();
  }

  return (
    <div className="mic-wrap">
      <button
        type="button"
        onClick={toggle}
        disabled={disabled || isBusy}
        className={`mic-btn ${recording ? "mic-btn--live" : ""} ${
          disabled ? "mic-btn--disabled" : ""
        }`}
      >
        <span className="mic-icon">{isBusy ? "🎧" : recording ? "⏹" : "🎤"}</span>
        <span className="mic-label">
          {isBusy
            ? "Saaras is listening..."
            : recording
            ? `Stop & Check (${elapsed}s)`
            : disabled
            ? "Waiting for your turn..."
            : "Tap to Sing!"}
        </span>
      </button>
      {micError && <p className="mic-error">{micError}</p>}
    </div>
  );
}
