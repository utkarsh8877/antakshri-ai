import React from "react";

/** Every song so far. Each one starts with the sound the one below it ended on. */
export default function SongChain({ room, me, replaysOff, onReplaysOn }) {
  const songs = [...room.played_songs].reverse();
  const about = songs[0]?.about;
  const card = about?.[me?.language_code] || about?.["en-IN"];
  return (
    <aside className="chain">
      {replaysOff && (
        <button type="button" className="code-btn replays-on" onClick={onReplaysOn}>
          Friends&apos; singing is off. Turn it on
        </button>
      )}
      {card && (
        <div className="about">
          <h2>What did they just sing?</h2>
          <p>{card}</p>
        </div>
      )}
      <h2>
        Song chain {room.total_songs > 0 && <span>{room.total_songs} sung</span>}
      </h2>
      {songs.length === 0 ? (
        <p className="chain-empty">No songs yet. The first one can start with any sound.</p>
      ) : (
        <ol>
          {songs.map((s) => (
            <li key={s.id}>
              <b>{s.first_sound}</b>
              <div>
                <strong>{s.song_title || `“${s.translit_text}”`}</strong>
                <small>
                  {[s.player_name, s.language_label !== "Auto" && s.language_label, `+${s.points}`].filter(Boolean).join(", ")}
                  {s.unverified && " (not checked)"}
                  {s.last_word && <><br />Ended on “{s.last_word}”</>}
                </small>
              </div>
              <b className="out">{s.last_sound}</b>
            </li>
          ))}
        </ol>
      )}
    </aside>
  );
}
