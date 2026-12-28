import React, { useEffect, useMemo, useRef } from "react";
import { encode } from "uqr";
import { inviteLink } from "../lib/invite.js";

/** The room's invite link as a QR code. Always dark on white, which every camera can read. */
export function RoomQr({ code }) {
  const { size, path } = useMemo(() => {
    const { data, size: across } = encode(inviteLink(code), { ecc: "M", border: 0 });
    const squares = data.flatMap((row, y) => row.map((dark, x) => (dark ? `M${x} ${y}h1v1h-1z` : "")));
    return { size: across, path: squares.join("") };
  }, [code]);
  return (
    <svg className="qr" viewBox={`-3 -3 ${size + 6} ${size + 6}`} role="img" aria-label={`QR code to join room ${code}`}>
      <path d={path} />
    </svg>
  );
}

/** Opened by the Invite button, for friends who turn up after the game has started. */
export default function InviteDialog({ code, copied, onSend, onClose }) {
  const ref = useRef(null);
  useEffect(() => {
    ref.current.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      className="invite"
      aria-labelledby="invite-title"
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current.close()}
    >
      <div>
        <h2 id="invite-title">Scan to join</h2>
        <RoomQr code={code} />
        <p className="invite-code">{code}</p>
        <button type="button" className="btn btn--main" onClick={onSend}>
          {copied ? "Link copied" : "Send the link"}
        </button>
        <button type="button" className="link-btn" onClick={() => ref.current.close()}>
          Close
        </button>
      </div>
    </dialog>
  );
}
