// One shared audio element. Phones only allow sound that follows a tap, so unlockAudio()
// runs on the tap that enters a room and the same element is reused after that.
const player = new Audio();
let run = 0;
let finish = null; // ends the sound that is playing now

const SILENCE = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";

export function unlockAudio() {
  player.src = SILENCE;
  player.play().catch(() => {});
}

export function stopAudio() {
  run += 1;
  player.pause();
  finish?.();
}

export const voice = (speech) =>
  speech?.audio_base64 ? { src: `data:audio/wav;base64,${speech.audio_base64}` } : null;

export const recording = (replay) => `data:${replay.type};base64,${replay.audio_base64}`;

function playOne({ src, seconds, onStart }, isCurrent) {
  return new Promise((resolve) => {
    let fade;
    let timeout = setTimeout(done, 8000); // the sound never started
    finish = done;

    function done() {
      if (finish !== done) return; // a newer sound has the player
      finish = null;
      clearTimeout(timeout);
      clearInterval(fade);
      player.onplaying = player.onended = player.onerror = player.onpause = null;
      player.volume = 1;
      resolve();
    }

    player.onplaying = () => {
      player.onplaying = null;
      clearTimeout(timeout);
      onStart?.();
      if (!seconds) return;
      timeout = setTimeout(() => {
        if (isCurrent()) player.pause();
        done();
      }, seconds * 1000);
      const endsAt = Date.now() + seconds * 1000;
      fade = setInterval(() => {
        player.volume = Math.max(0, Math.min(1, (endsAt - Date.now()) / 300));
      }, 100);
    };
    player.onended = done;
    player.onerror = done;
    player.volume = 1;
    player.src = src;
    player.play().catch(done);
  });
}

/** Play sounds one after another. Starting a new list, or stopAudio(), cancels the old one. */
export async function playInOrder(sounds) {
  stopAudio();
  const mine = run;
  const isCurrent = () => mine === run;
  for (const sound of sounds.filter(Boolean)) {
    if (!isCurrent()) return false;
    if (sound.step) sound.step(); // something to do between two sounds
    else await playOne(sound, isCurrent);
  }
  return isCurrent();
}
