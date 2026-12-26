/** What the finished game looked like, from the songs still in the room. */
export function recap(room) {
  const languages = [...new Set(room.played_songs.map((s) => s.language_label))].filter((l) => l && l !== "Auto");
  return { languages, songs: room.played_songs };
}

export const titleOf = (song) => song.song_title || song.translit_text;

export function shareText(room, me) {
  const { languages } = recap(room);
  const rival = room.players.find((p) => p.is_ai);
  const own = room.players.find((p) => p.id === me?.id);
  const result = rival
    ? `${room.winner.id === me?.id ? "I beat" : "I lost to"} Bulbul, an AI that plays antakshari, ${own?.score ?? 0}-${rival.score}`
    : `${room.winner.name} won our antakshari with ${room.winner.score} points`;
  return `${result}. ${room.total_songs} songs${languages.length ? ` in ${languages.join(", ")}` : ""}.`;
}

/** A square poster of the result, in the game's own colours. */
export async function resultCard(room, me) {
  await document.fonts?.ready;
  const size = 1080;
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const c = canvas.getContext("2d");
  const font = (px, weight = 800) => `${weight} ${px}px "Anek Latin", "Anek Devanagari", sans-serif`;
  const fit = (text, width) => {
    if (c.measureText(text).width <= width) return text;
    let cut = text;
    while (cut && c.measureText(`${cut}…`).width > width) cut = cut.slice(0, -1);
    return `${cut.trimEnd()}…`;
  };
  const won = room.winner.id === me?.id;
  const [paper, text, accent] = won ? ["#ffc21a", "#1f0a18", "#d3125a"] : ["#0b5069", "#ffffff", "#ffc21a"];
  c.fillStyle = paper;
  c.fillRect(0, 0, size, size);
  c.fillStyle = text;
  c.font = font(40);
  c.fillText("Antakshri AI", 72, 108);
  c.font = font(132);
  c.fillText(fit(won ? "I won!" : `${room.winner.name} won!`, 936), 72, 262);

  c.font = font(44, 700);
  room.players.slice(0, 2).forEach((p, i) => c.fillText(fit(`${p.name}  ${p.score}`, 440), 72 + i * 470, 340));

  room.played_songs.slice(-7).forEach((s, i) => {
    const y = 440 + i * 76;
    c.fillStyle = accent;
    c.font = font(50);
    c.fillText(s.first_sound || "", 72, y);
    c.textAlign = "right";
    c.fillText(s.last_sound || "", size - 72, y);
    c.textAlign = "left";
    c.fillStyle = text;
    c.font = font(42, 600);
    c.fillText(fit(titleOf(s), 680), 190, y);
  });
  c.font = font(34, 600);
  c.fillText(fit(window.location.host, 936), 72, size - 64);
  return new Promise((done) => canvas.toBlob(done, "image/png"));
}
