import React, { useEffect, useState } from "react";

/** Counts down to room.endsAt; the server decides when time is up. */
export default function TurnTimer({ room }) {
  const secondsLeft = () => (room.endsAt ? Math.max(0, (room.endsAt - Date.now()) / 1000) : null);
  const [left, setLeft] = useState(secondsLeft);

  useEffect(() => {
    setLeft(secondsLeft());
    if (!room.endsAt) return undefined;
    const id = setInterval(() => setLeft(secondsLeft()), 250);
    return () => clearInterval(id);
  }, [room.endsAt]);

  // Extra seconds cover the AI's song, so the clock appears once the real turn begins.
  if (left == null || left > room.turn_seconds) return null;
  const share = Math.min(100, (left / room.turn_seconds) * 100);
  return (
    <div className={`timer ${left <= 10 ? "timer--low" : ""}`} role="timer" aria-label="Time left">
      <div className="timer-track" aria-hidden="true">
        <div className="timer-fill" style={{ width: `${share}%` }} />
      </div>
      <span>{Math.ceil(left)}</span>
    </div>
  );
}
