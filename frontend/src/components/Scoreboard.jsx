import React from "react";
import Avatar from "./Avatar.jsx";

/** hostId is only given before the game starts, when nobody is on the mic yet. */
export default function Scoreboard({ room, me, singerId, hostId }) {
  return (
    <section className="scores" aria-label="Scores">
      {room.players.map((p) => {
        const active = !hostId && !room.winner && p.id === (singerId ?? room.current_player_id);
        const share = Math.min(100, (Math.max(0, p.score) / room.win_score) * 100);
        return (
          <div key={p.id} className={`score ${active ? "score--active" : ""}`}>
            <Avatar avatar={p.avatar} />
            <div className="score-who">
              <strong>{p.name}</strong>
              <small>
                {active ? "On the mic" : p.id === hostId ? "Host" : p.id === me?.id ? "You" : p.is_ai ? `${p.language_label}, ${room.level}` : p.language_label}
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
