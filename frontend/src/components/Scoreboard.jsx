import React from "react";
import { PlayerIcon } from "./Icons.jsx";

export default function Scoreboard({ room, me, performing }) {
  return (
    <section className="scores" aria-label="Scores">
      {room.players.map((p) => {
        const active = !room.winner && (performing ? p.is_ai : p.id === room.current_player_id);
        const share = Math.min(100, (Math.max(0, p.score) / room.win_score) * 100);
        return (
          <div key={p.id} className={`score ${active ? "score--active" : ""}`}>
            <PlayerIcon avatar={p.avatar} />
            <div className="score-who">
              <strong>{p.name}</strong>
              <small>
                {p.id === me?.id && "You, "}
                {active ? (p.id === me?.id ? "on the mic" : "On the mic") : p.language_label}
                {p.streak >= 2 && `, ${p.streak} in a row`}
              </small>
            </div>
            <b>{p.score}</b>
            <div className="score-bar">
              <div style={{ width: `${share}%` }} />
            </div>
          </div>
        );
      })}
      <p className="score-goal">First to {room.win_score} wins</p>
    </section>
  );
}
