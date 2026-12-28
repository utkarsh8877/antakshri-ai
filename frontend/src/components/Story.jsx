import React from "react";

// The game's name, split before its last syllable. In every script that syllable is an R.
const NAMES = [
  ["en", "Antaksh", "ri", "English"],
  ["hi", "अंताक्ष", "री", "Hindi, Marathi"],
  ["ml", "അന്താക്ഷ", "രി", "Malayalam"],
  ["pa", "ਅੰਤਾਕਸ਼", "ਰੀ", "Punjabi"],
  ["ta", "அந்தாக்ஷ", "ரி", "Tamil"],
  ["bn", "অন্তাক্ষ", "রী", "Bengali"],
  ["te", "అంత్యాక్ష", "రి", "Telugu"],
  ["gu", "અંતાક્ષ", "રી", "Gujarati"],
  ["kn", "ಅಂತ್ಯಾಕ್ಷ", "ರಿ", "Kannada"],
  ["or", "ଅନ୍ତାକ୍ଷ", "ରୀ", "Odia"],
];

// Real songs from songs.txt that link up by the game's own rules (phonetics.py): R, B, M, R, M, K, then N.
// Each has its first sound in the singer's script, and the title split around the part that decides the next song.
const CHAIN = [
  ["ta", "ர", "Rowdy Ba", "by", "Tamil", "B"],
  ["te", "బ", "Butta Bom", "ma", "Telugu", "M"],
  ["ml", "മ", "Mala", "re", "Malayalam", "R"],
  ["kn", "ರ", "Ra Ra Rakkam", "ma", "Kannada", "M"],
  ["pa", "ਮ", "Mundian To Bach ", "Ke", "Punjabi", "K"],
  ["hi", "क", "Kun Faya Ku", "n", "Hindi", "N"],
];

/** Below the poster: what the name means, a game in six languages, and the letter it leaves you. */
export default function Story({ onPlay }) {
  return (
    <>
      <section className="names" id="story">
        <h2 tabIndex={-1}>Anta is the end. Akshar is a letter.</h2>
        <ul>
          {NAMES.map(([lang, start, end, label]) => (
            <li key={lang}>
              <span lang={lang}>
                {start}
                <b>{end}</b>
              </span>
              <small>{label}</small>
            </li>
          ))}
        </ul>
        <p>However you write it, it ends on an R. So the next person sings a song that starts with one.</p>
      </section>

      <section className="links">
        <div className="links-lead">
          <h2>Six songs, six languages, one game.</h2>
          <p>The last consonant decides, not the vowel after it. That&apos;s why Rowdy Baby hands over a B.</p>
        </div>
        <ol>
          {CHAIN.map(([lang, letter, start, end, label, next]) => (
            <li key={start}>
              <span className="links-letter" lang={lang} aria-hidden="true">{letter}</span>
              <div>
                <strong>
                  {start}
                  <b>{end}</b>
                </strong>
                <small>{label}, ends on {next}</small>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="your-turn">
        <span className="your-turn-letter" aria-hidden="true">N</span>
        <div>
          <h2>Your turn. Sing something with N.</h2>
          <p>10 points a song, and the first to 60 wins. Play Bulbul, our AI, or send friends a link.</p>
          <button type="button" className="btn btn--gold" onClick={onPlay}>
            Play antakshri
          </button>
        </div>
      </section>
    </>
  );
}
