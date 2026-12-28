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

const STEP = 0.9; // seconds for the gold to pass from one song to the next

/** Below the poster: what the name means, then a game in six languages that ends with you. */
export default function Story({ onPlay }) {
  return (
    <>
      <section className="names" id="story">
        <div className="story-lead">
          <h2 tabIndex={-1}>Anta is the end. Akshar is a letter.</h2>
          <p>However you write it, it ends on an R. So the next person sings a song that starts with one.</p>
        </div>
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
      </section>

      <section className="links">
        <div className="story-lead">
          <h2>Six songs, six languages, then you.</h2>
          <p>The last consonant decides, not the vowel after it. That&apos;s why Rowdy Baby hands over a B.</p>
        </div>
        <ol>
          {CHAIN.map(([lang, letter, start, end, label, next], i) => (
            <li key={start}>
              <span className="links-letter" lang={lang} aria-hidden="true" style={{ animationDelay: `${i * STEP}s` }}>
                {letter}
              </span>
              <div>
                <strong>
                  {start}
                  <b style={{ animationDelay: `${(i + 0.5) * STEP}s` }}>{end}</b>
                </strong>
                <small>{label}, ends on {next}</small>
              </div>
            </li>
          ))}
        </ol>
        <div className="links-you">
          <span className="links-letter" aria-hidden="true">N</span>
          <h2>Your turn. Sing something with N.</h2>
          <button type="button" className="btn btn--gold" onClick={onPlay}>
            Play antakshri
          </button>
        </div>
      </section>
    </>
  );
}
