import React, { useEffect, useRef, useState } from "react";
import { MicIcon, StopIcon } from "./Icons.jsx";

const MAX_SECONDS = 28;
// Browsers tidy up speech for calls by default, which can cut into held notes. Bulbul is
// stopped before recording starts, so there is no echo to remove either.
const FOR_SINGING = { echoCancellation: false, noiseSuppression: false, autoGainControl: true };
const HEARD = 0.05; // louder than a quiet room
const SILENT_AFTER = 3000;
const HUSH_WAIT = 700; // on a slow connection, record anyway

export default function MicRecorder({ disabled, onStart, onStop, onAudioReady, isBusy, shared }) {
  const [recording, setRecording] = useState(false);
  const [starting, setStarting] = useState(false); // the other phones are going quiet
  const [elapsed, setElapsed] = useState(0);
  const [silent, setSilent] = useState(false);
  const [micError, setMicError] = useState("");
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);
  const dialRef = useRef(null);
  const goneRef = useRef(false);
  const meterRef = useRef(null);
  const startedRef = useRef(0);

  useEffect(() => {
    goneRef.current = false;
    return () => {
      goneRef.current = true; // the turn moved on, so this recording is not sent
      clearInterval(timerRef.current);
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
        onStop?.();
      }
    };
  }, []);

  /** The rings around the button grow with your voice, so you can see the mic hears you. */
  function startMeter(stream) {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    ctx.createMediaStreamSource(stream).connect(analyser);
    const samples = new Uint8Array(analyser.fftSize);
    const startedAt = performance.now();
    let heard = false;
    let level = 0;
    let frame;
    const draw = () => {
      analyser.getByteTimeDomainData(samples);
      const loudest = samples.reduce((max, v) => Math.max(max, Math.abs(v - 128)), 0) / 128;
      const now = Math.min(1, loudest * 1.6);
      level = Math.max(now, level * 0.9); // jump up with the voice, then settle
      dialRef.current?.style.setProperty("--level", level.toFixed(3));
      if (!heard && loudest > HEARD) {
        heard = true;
        setSilent(false);
      } else if (!heard && ctx.state === "running" && performance.now() - startedAt > SILENT_AFTER) {
        setSilent(true);
      }
      frame = requestAnimationFrame(draw);
    };
    draw();
    meterRef.current = () => {
      cancelAnimationFrame(frame);
      setSilent(false);
      ctx.close();
    };
  }

  async function startRecording() {
    setMicError("");
    setStarting(true);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: FOR_SINGING });
      if (goneRef.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      const hushed = onStart?.();
      if (shared) {
        await Promise.race([hushed, new Promise((resolve) => setTimeout(resolve, HUSH_WAIT))]);
        if (goneRef.current) {
          stream.getTracks().forEach((t) => t.stop());
          onStop?.();
          return;
        }
      }
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstop = () => {
        const seconds = (performance.now() - startedRef.current) / 1000;
        meterRef.current?.();
        stream.getTracks().forEach((t) => t.stop());
        if (goneRef.current) return;
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        if (blob.size > 0) onAudioReady(blob, seconds);
      };

      recorder.start();
      startedRef.current = performance.now();
      startMeter(stream);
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
      onStop?.();
      setMicError("The mic is blocked. Allow it in your browser, or type a line below.");
    } finally {
      setStarting(false);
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
    if (isBusy || starting) return;
    if (recording) stopRecording(); // even if the turn has just ended
    else if (!disabled) startRecording();
  }

  const label = isBusy ? "Checking your song" : recording ? "Tap to finish" : starting ? "Get ready" : disabled ? "Wait for your turn" : "Tap to sing";
  return (
    <div className="mic">
      <div className="mic-dial" ref={dialRef}>
        {recording && <><i /><i /></>}
        <button
          type="button"
          onClick={toggle}
          disabled={(disabled && !recording) || isBusy}
          className={recording ? "live" : ""}
          style={{ "--sung": `${(elapsed / MAX_SECONDS) * 100}%` }}
          aria-label={label}
        >
          {recording ? <StopIcon /> : <MicIcon />}
        </button>
      </div>
      <strong>{label}</strong>
      {recording && (silent ? <small role="status">I can&apos;t hear you. Is the mic on?</small> : <small>{MAX_SECONDS - elapsed}s left</small>)}
      {shared && !disabled && !recording && !isBusy && <small>Your friends will hear it</small>}
      {micError && <p role="alert">{micError}</p>}
    </div>
  );
}
