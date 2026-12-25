import React, { useEffect, useState } from "react";

/** Counts down from the server's seconds_left; the server decides when time is up. */
export default function TurnTimer({ room }) {
  const [left, setLeft] = useState(room.seconds_left);

  useEffect(() => {
    setLeft(room.seconds_left);
    if (room.seconds_left == null) return undefined;
    const endsAt = Date.now() + room.seconds_left * 1000;
    const id = setInterval(() => setLeft(Math.max(0, (endsAt - Date.now()) / 1000)), 250);
    return () => clearInterval(id);
  }, [room]);

  if (left == null) return null;
  const share = Math.min(100, (left / room.turn_seconds) * 100);
  return (
    <div className={`timer ${left <= 10 ? "timer--low" : ""}`} role="timer" aria-label="Time left">
      <div className="timer-track">
        <div className="timer-fill" style={{ width: `${share}%` }} />
      </div>
      <span>{Math.ceil(left)}s</span>
    </div>
  );
}
