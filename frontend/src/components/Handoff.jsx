import React, { useLayoutEffect, useRef, useState } from "react";

const HOLD = 850; // long enough to read the word
const FLY = 520;

/** Split a word around the letter that carries its last sound: rakhna is rakh, n, a. */
export function splitAtSound(word, sound) {
  let at = word.toLowerCase().lastIndexOf(sound.toLowerCase());
  let size = sound.length;
  if (at < 0) {
    // Some letters share a sound, so the word may spell it differently.
    at = Math.max(0, word.search(/[^aeiou][aeiou]*$/i));
    size = 1;
  }
  return [word.slice(0, at), word.slice(at, at + size), word.slice(at + size)];
}

/**
 * The last word sung, whose last sound flies out to become the next target. It only
 * covers the letters, so the mic can be used at once.
 */
export default function Handoff({ singer, word, sound }) {
  const [done, setDone] = useState(false);
  const wordRef = useRef(null);
  const letterRef = useRef(null);

  useLayoutEffect(() => {
    const target = wordRef.current.parentElement;
    const letter = target.querySelector(".target-letters span");
    const from = letterRef.current.getBoundingClientRect();
    const to = letter.getBoundingClientRect();
    const x = from.x + from.width / 2 - (to.x + to.width / 2);
    const y = from.y + from.height / 2 - (to.y + to.height / 2);
    const start = `translate(${x}px, ${y}px) scale(${from.height / to.height})`;

    const flight = letter.animate(
      [
        { transform: start, color: "#ffc21a" },
        { transform: "scale(1.08)", color: "#fff", offset: 0.75 },
        { transform: "none", color: "#fff" },
      ],
      { delay: HOLD, duration: FLY, easing: "cubic-bezier(0.3, 0.7, 0.2, 1)", fill: "backwards" }
    );
    const rest = [...target.querySelectorAll(":scope > p, .target-letters .mine, .target-others")];
    const others = rest.map((el) =>
      el.animate([{ opacity: 0 }, { opacity: 1 }], { delay: HOLD + FLY * 0.7, duration: 250, fill: "backwards" })
    );
    // The flying letter already sits exactly on this one.
    letterRef.current.style.visibility = "hidden";
    const leave = wordRef.current.animate([{ opacity: 1 }, { opacity: 0 }], { delay: HOLD, duration: 180, fill: "both" });
    flight.onfinish = () => setDone(true);
    return () => [flight, leave, ...others].forEach((a) => a.cancel());
  }, []);

  if (done) return null;
  const [before, letter, after] = splitAtSound(word, sound);
  return (
    <div className="handoff" ref={wordRef} aria-hidden="true">
      <p>{singer} ended on</p>
      <div style={{ "--letters": word.length }}>
        {before}<b ref={letterRef}>{letter}</b>{after}
      </div>
    </div>
  );
}
