import React from "react";
import Avatar from "./Avatar.jsx";
import { RoomQr } from "./Invite.jsx";

/** Before a room's game: friends gather, the host starts it, and every screen counts 3, 2, 1. */
export default function Lobby({ room, host, isHost, count, busy, copied, error, onInvite, onStart }) {
  const look = `stage ${isHost ? "stage--mine" : "stage--away"}`;

  if (count) {
    return (
      <main className={look}>
        <div className="countdown" role="status">
          <p>{isHost ? "You sing first" : `${room.current_player_name} sings first`}</p>
          <b key={count}>{count}</b>
        </div>
      </main>
    );
  }

  const friends = room.players.length - 1;
  return (
    <main className={look}>
      <div className="stage-top">
        <h2>{isHost ? "Get your friends in" : `Waiting for ${host.name} to start`}</h2>
      </div>
      <div className="target">
        <p>Friends can scan this to join</p>
        <div className="gather">
          <RoomQr code={room.code} />
          <button type="button" className="big-code" onClick={onInvite}>
            {room.code}
            <small>{copied ? "Link copied" : "Tap to send the link"}</small>
          </button>
        </div>
      </div>
      <div className="lobby-foot">
        {isHost ? (
          <>
            <p role="status">
              {friends === 0 ? "Nobody has joined yet" : friends === 1 ? "1 friend is here" : `${friends} friends are here`}
            </p>
            <button type="button" className="btn btn--gold" onClick={onStart} disabled={busy}>
              Start the game
            </button>
          </>
        ) : (
          <div className="thinking" aria-hidden="true">
            <Avatar avatar={host.avatar} />
            <span /><span /><span />
          </div>
        )}
        {error && <p role="alert">{error}</p>}
      </div>
    </main>
  );
}
