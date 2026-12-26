import React, { useEffect, useState } from "react";
import { getHint } from "../lib/api.js";

export default function HintPanel({ room, disabled }) {
  const [hints, setHints] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // Hints belong to one turn.
  useEffect(() => {
    setHints([]);
    setError("");
  }, [room.code, room.round_number, room.target_sound]);

  async function ask() {
    setLoading(true);
    setError("");
    try {
      const res = await getHint(room.code);
      if (res.ok) setHints((prev) => [...prev, res]);
      else setError(res.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const left = room.max_hints - room.hints_used;
  return (
    <>
      <button type="button" className="side-btn side-btn--hint" onClick={ask} disabled={disabled || loading || left <= 0}>
        {loading ? "Thinking" : left > 0 ? "Get a hint" : "No hints left"}
        {left > 0 && <small>{left} left, 2 points each</small>}
      </button>
      {(hints.length > 0 || error) && (
        <ol className="hint-list" aria-live="polite">
          {hints.map((h) => (
            <li key={h.level}>{h.text}</li>
          ))}
          {error && <li>{error}</li>}
        </ol>
      )}
    </>
  );
}
