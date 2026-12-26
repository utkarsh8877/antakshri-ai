import React, { useState } from "react";
import { recap, resultCard, shareText, titleOf } from "../lib/share.js";
import Avatar from "./Avatar.jsx";

/** The end of a game: the result, every song in the chain, and a poster to share. */
export default function GameOver({ room, me, busy, onRestart }) {
  const [note, setNote] = useState("");
  const won = room.winner.id === me?.id;
  const { songs, languages } = recap(room);

  async function share() {
    setNote("");
    const text = shareText(room, me);
    const blob = await resultCard(room, me);
    const file = new File([blob], "antakshri-result.png", { type: "image/png" });
    if (navigator.canShare?.({ files: [file] })) {
      try {
        await navigator.share({ files: [file], text });
        return;
      } catch (err) {
        if (err.name === "AbortError") return; // they closed the share sheet
      }
    }
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = file.name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    const copied = await navigator.clipboard?.writeText(text).then(() => true, () => false);
    setNote(copied ? "Poster saved and caption copied." : "Poster saved.");
  }

  return (
    <main className={`stage ${won || !room.winner.is_ai ? "stage--won" : "stage--away"}`}>
      <div className="win">
        <Avatar avatar={room.winner.avatar} />
        <h2>{won ? "You win!" : `${room.winner.name} wins!`}</h2>
        <p>
          {room.players.map((p) => `${p.name} ${p.score}`).join(", ")}
          <br />
          {room.total_songs} songs{languages.length > 0 && ` in ${languages.join(", ")}`}
        </p>
        <ol className="win-chain" aria-label="Songs in this game">
          {songs.map((s) => (
            <li key={s.id}>
              <b>{s.first_sound}</b> {titleOf(s)}
            </li>
          ))}
        </ol>
        <div className="win-actions">
          <button type="button" className="btn btn--main" onClick={onRestart} disabled={busy}>
            {won ? "Play again" : "Rematch"}
          </button>
          <button type="button" className="btn btn--dark" onClick={share}>
            Share the result
          </button>
        </div>
        {note && <p role="status">{note}</p>}
      </div>
    </main>
  );
}
