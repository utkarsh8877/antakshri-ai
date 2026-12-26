import React from "react";

/* Calm, flat portraits in the poster's own colours, on a 100 x 100 tile. */
const INK = "#1f0a18";
const PINK = "#d3125a";
const BLUE = "#0b5069";
const GOLD = "#ffc21a";
const HAIR = "#2b1620";
const GREY = "#d9d3da";

const line = (width, stroke = INK) => ({
  fill: "none", stroke, strokeWidth: width, strokeLinecap: "round", strokeLinejoin: "round",
});

/** Shoulders, neck, ears and head. */
const Person = ({ skin, shade, top, children }) => (
  <>
    <path d="M14 102c0-15 13-22 36-22s36 7 36 22z" fill={top} />
    {children}
    <path d="M42 66h16v13c0 5-3 8-8 8s-8-3-8-8z" fill={shade} />
    <circle cx="29.500" cy="52" r="4.500" fill={skin} />
    <circle cx="70.500" cy="52" r="4.500" fill={skin} />
    <path d="M30 45c0-13 8-21 20-21s20 8 20 21v7c0 13-9 22-20 22s-20-9-20-22z" fill={skin} />
  </>
);

/** The same quiet face for everyone: small eyes, soft brows, an easy smile. */
const Face = ({ shade, brow = HAIR, smile = "M43 62q7 5.500 14 0" }) => (
  <>
    <ellipse cx="41.500" cy="49.500" rx="2.300" ry="3" fill={INK} />
    <ellipse cx="58.500" cy="49.500" rx="2.300" ry="3" fill={INK} />
    <path d="M37.500 42.500q4-2.500 7.500-.8M55 41.700q3.500-1.700 7.500.8" {...line(2, brow)} />
    <path d="M50 51.500q2.500 4-.5 4.800" {...line(1.800, shade)} />
    {smile && <path d={smile} {...line(2.200)} />}
  </>
);
const Glasses = () => (
  <g {...line(1.900)}>
    <circle cx="41.500" cy="49.500" r="7.200" /><circle cx="58.500" cy="49.500" r="7.200" /><path d="M48.700 49q1.300-1 2.600 0" />
  </g>
);
const Bindi = ({ color = PINK }) => <circle cx="50" cy="38.500" r="1.700" fill={color} />;
const Earrings = () => (
  <g fill={GOLD}><circle cx="29.500" cy="59.500" r="2.500" /><circle cx="70.500" cy="59.500" r="2.500" /></g>
);

const LongHair = () => (
  <>
    <path d="M24 88c-7-24-6-70 26-70s33 46 26 70z" fill={HAIR} />
    <Person skin="#d1946a" shade="#b3764d" top={PINK} />
    <path d="M29 51c-2-20 7-31 21-31s23 11 21 31c-3-9-11-13-17-20-5 8-19 11-25 20z" fill={HAIR} />
    <Face shade="#a3663f" /><Earrings />
    <g fill="#fff"><circle cx="70" cy="28" r="3.200" /><circle cx="73.500" cy="33.500" r="3.200" /><circle cx="75.500" cy="40" r="3.200" /></g>
  </>
);
const Turban = () => (
  <>
    <Person skin="#c58a5f" shade="#a56d44" top={BLUE} />
    <path d="M30 50c2 7 6 8 11 8 6-2 12-2 18 0 5 0 9-1 11-8 2 18-6 31-20 31S28 68 30 50z" fill={HAIR} />
    <path d="M43.500 62.500h13q-2 4.500-6.500 4.500t-6.500-4.500z" fill="#fff" />
    <Face shade="#935c36" smile={null} />
    <path d="M27 42C22 21 34 11 50 11s28 10 23 31c-7-6-14-8-23-8s-16 2-23 8z" fill={PINK} />
    <path d="M28 38c4-11 13-18 26-21M34 34c6-7 15-11 28-12" {...line(2, "#ab0a46")} />
  </>
);
const SideParting = () => (
  <>
    <Person skin="#dfa97f" shade="#c1875c" top={INK}><path d="M40 80l10 9 10-9" {...line(3, "#fff")} /></Person>
    <path d="M29 47c-3-18 6-28 22-28 13 0 22 9 20 28-2-5-4-8-6-13-11 1-21-1-27-6-2 7-6 12-9 19z" fill={HAIR} />
    <Face shade="#b27a50" />
  </>
);
const Headphones = () => (
  <>
    <path d="M25 71c-5-32 5-52 25-52s30 20 25 52c-6 3-12 3-16 0H41c-4 3-10 3-16 0z" fill="#5a2a22" />
    <Person skin="#e6b48c" shade="#c99467" top={GOLD} />
    <path d="M29 49c-2-18 7-29 21-29s23 11 21 29c-2-4-3-8-4-11H33c-1 3-2 7-4 11z" fill="#5a2a22" />
    <Face shade="#b98257" brow="#5a2a22" />
    <path d="M26 48C24 27 35 15 50 15s26 12 24 33" {...line(3.500, BLUE)} />
    <rect x="21" y="44" width="9" height="17" rx="4.500" fill={BLUE} /><rect x="70" y="44" width="9" height="17" rx="4.500" fill={BLUE} />
  </>
);
const Braid = () => (
  <>
    <Person skin="#b27a50" shade="#935f39" top={GOLD} />
    <path d="M28 53c-4-22 6-34 22-34s26 12 22 34c-3-5-5-9-6-14-7-1-13-5-16-10-3 5-9 9-16 10-1 5-3 9-6 14z" fill={HAIR} />
    <path d="M68 50c8 4 8 12 6 17 4 5 3 11 0 15 1 5-1 8-3 10-4-3-5-7-4-11-3-5-3-10 0-14-3-6-2-12 1-17z" fill={HAIR} />
    <path d="M67 82h9" {...line(3, PINK)} />
    <Face shade="#824f2c" /><Bindi /><circle cx="29.500" cy="59.500" r="2.500" fill={GOLD} />
  </>
);
const Curls = () => (
  <>
    <g fill={HAIR}>
      <circle cx="50" cy="26" r="14" /><circle cx="36" cy="30" r="11" /><circle cx="64" cy="30" r="11" /><circle cx="29.500" cy="41" r="8" /><circle cx="70.500" cy="41" r="8" />
    </g>
    <Person skin="#96623d" shade="#7a4c2b" top="#fff" />
    <path d="M30 45c0-9 5-14 11-16 7 4 17 4 22 1 4 3 7 8 7 15 2-14-5-24-20-24s-22 10-20 24z" fill={HAIR} />
    <Face shade="#6b4124" /><Glasses />
  </>
);
const Grandmother = () => (
  <>
    <circle cx="50" cy="18" r="9" fill={GREY} />
    <Person skin="#cf9a72" shade="#b07a52" top="#fff" />
    <path d="M29 50c-3-19 7-29 21-29s24 10 21 29c-4-9-13-13-21-19-8 6-17 10-21 19z" fill={GREY} />
    <path d="M14 102c0-14 11-20 28-22l22 22z" fill={PINK} /><path d="M42 80l22 22" {...line(2.500, GOLD)} />
    <Face shade="#a26c45" brow="#a79fab" /><Glasses /><Bindi /><Earrings />
  </>
);
const Cap = () => (
  <>
    <Person skin="#c98f64" shade="#aa7048" top={PINK} />
    <path d="M29 50c-1-6 0-11 1-14h40c1 3 2 8 1 14-2-3-3-6-3-9H32c0 3-1 6-3 9z" fill={HAIR} />
    <path d="M29 37c-1-13 8-21 21-21s22 8 21 21z" fill={BLUE} /><path d="M27 37c12-4 34-4 46 0 1 3-1 4-3 4-12-3-28-3-40 0-2 0-4-1-3-4z" fill="#083c50" />
    <Face shade="#98603a" />
  </>
);
const Hijab = () => (
  <>
    <path d="M14 102c0-13 9-18 12-28-3-34 6-57 24-57s27 23 24 57c3 10 12 15 12 28z" fill={BLUE} />
    <path d="M32 47c0-12 7-19 18-19s18 7 18 19v5c0 12-8 21-18 21s-18-9-18-21z" fill="#dca67c" />
    <path d="M27 68c10 14 34 15 46 1 3 12-8 21-23 21S25 81 27 68z" fill="#146a88" />
    <Face shade="#b67d53" />
  </>
);
const Moustache = () => (
  <>
    <Person skin="#bd8359" shade="#9d663f" top="#fff"><path d="M50 82v20" {...line(1.800, "#cbbfc7")} /></Person>
    <path d="M29 50c-3-20 7-31 21-31s24 11 21 31c-3-4-4-9-4-14-10-3-24-3-34 0 0 5-1 10-4 14z" fill={HAIR} />
    <path d="M29 50c-1-5-1-9 0-13l4-1c0 5-1 10-4 14zM71 50c1-5 1-9 0-13l-4-1c0 5 1 10 4 14z" fill={GREY} />
    <Face shade="#8c5732" smile="M46 65.500q4 2.500 8 0" />
    <path d="M50 58.500c-4-1.500-9 0-11 4 4 1 8 .5 11-1 3 1.500 7 2 11 1-2-4-7-5.500-11-4z" fill={HAIR} />
  </>
);
/** A red-whiskered bulbul: black crest, brown wings, red cheeks. */
const Bulbul = () => (
  <>
    <path d="M14 102c1-24 13-38 36-38s35 14 36 38z" fill="#8a5535" />
    <path d="M31 102c0-18 6-30 19-30s19 12 19 30z" fill="#ffe9cf" />
    <path d="M27 50c0-9 4-15 9-19 6-5 11-11 11-20 9 5 14 12 17 19 6 4 9 11 9 20 0 13-10 21-23 21s-23-8-23-21z" fill={HAIR} />
    <path d="M29 58c5-3 11 0 12 5-1 4-5 5-8 3-2-2-4-5-4-8zM71 58c-5-3-11 0-12 5 1 4 5 5 8 3 2-2 4-5 4-8z" fill="#fff" />
    <circle cx="33" cy="56" r="3.600" fill={PINK} /><circle cx="67" cy="56" r="3.600" fill={PINK} />
    <circle cx="41" cy="46.500" r="4.200" fill="#fff" /><circle cx="59" cy="46.500" r="4.200" fill="#fff" />
    <circle cx="41.500" cy="47" r="2.600" fill={INK} /><circle cx="58.500" cy="47" r="2.600" fill={INK} />
    <path d="M44 54q6-6 12 0l-6 8z" fill={GOLD} />
  </>
);

// The server stores a player's avatar as an emoji. Each one stands for a portrait here.
const ROSE = "#ffc4d7", SKY = "#a8d8e4", SUN = "#ffd768";
export const PORTRAITS = {
  "🎤": { label: "Woman with flowers in her hair", ground: SUN, Art: LongHair },
  "🥁": { label: "Man in a turban", ground: SKY, Art: Turban },
  "🎸": { label: "Man with a side parting", ground: ROSE, Art: SideParting },
  "🎧": { label: "Woman with headphones", ground: SKY, Art: Headphones },
  "🎶": { label: "Woman with a braid", ground: ROSE, Art: Braid },
  "🪩": { label: "Man with curly hair and glasses", ground: SUN, Art: Curls },
  "🎹": { label: "Grandmother in a sari", ground: SKY, Art: Grandmother },
  "🔥": { label: "Boy in a cap", ground: SUN, Art: Cap },
  "🌟": { label: "Woman in a hijab", ground: ROSE, Art: Hijab },
  "🪘": { label: "Man with a moustache", ground: SKY, Art: Moustache },
  "🐦": { label: "Bulbul", ground: SUN, Art: Bulbul },
};

export default function Avatar({ avatar }) {
  const { ground, Art } = PORTRAITS[avatar] || PORTRAITS["🎤"];
  return (
    <svg className="avatar" viewBox="0 0 100 100" aria-hidden="true">
      <rect width="100" height="100" fill={ground} />
      <Art />
    </svg>
  );
}
