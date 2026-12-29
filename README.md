# Antakshri AI

A multiplayer antakshari game for the browser. You sing a line in any of 11 languages, and the game works out the sound your song ended on and passes it to the next player.

**[Play it](https://antakshri-ai.onrender.com)** · [Sarvam models](#sarvam-models) · [How it works](#how-it-works) · [Run it locally](#getting-started) · [Report a problem](https://github.com/utkarsh8877/antakshri-ai/issues)

![Three phones in one room. Riya sang Kabira, so the next song starts with R, shown in Devanagari, Gurmukhi and Tamil script.](docs/one-room-three-scripts.png)

*Riya sang "Kabira", so Simran needs a song that starts with R. Each player sees the letter in their own script.*

Antakshari is the game Indian families play on long journeys: each song has to start with the sound the last one ended on. This version matches sounds rather than spelling, so each player can sing in a different language.

## Features

**Playing together**
- Rooms for up to 10 people, joined by link, QR code or a five-character code. No accounts.
- The host starts the game, and a 3-2-1 countdown runs on every screen.
- While someone sings, their friends guess which song it will be, for points.
- Friends then hear the recording and can send reactions. Other phones go quiet during the singing, so they don't end up in the recording.
- If you refresh or lose signal, you return to your place in the room.

**Playing alone**
- Solo games against Bulbul, an AI player that answers with a clip of a real song.
- Three levels, which change the clock, how often Bulbul gets stuck and how awkward its letters are.

**During a game**
- Hindi, Punjabi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Odia and English, mixed freely in one room.
- A spoken call for the next sound, in the next player's language.
- Hints in three steps: the album cover, a clip, then the title.
- A song chain, with a short note about each known song translated for every player.
- Typing instead of singing, for when you can't sing out loud.
- A result poster to share, dark mode, and an installable app.

![The host's lobby with a QR code, the countdown on a friend's phone, and the winner's screen with every song in the chain.](docs/start-to-finish.png)

## Rules

| What you do | Points |
|---|---|
| Sing a song the game recognises | 10 |
| Sing a song it can't confirm | 5 |
| Sing another recognised song in a row | 5 extra each time |
| Take a hint, up to 3 a turn | costs 2 |
| Guess a friend's song correctly | 5 |
| Guess a different song that's on the list and fits the letter | 1 |
| Leave Bulbul with no song | 20 |

The first to 60 wins, but you can't reach 60 on a guess. A turn lasts 60 seconds, and the clock stops while you sing. You can swap the hint song for free once a turn. If you pass in solo, Bulbul takes your sound and the points. In a room, the sound resets once everyone has passed.

| Solo level | Clock | Bulbul |
|---|---|---|
| Easy | 90s | can't think of a song about 3 turns in 10, and leaves you easier letters |
| Medium | 60s | answers as long as it has a song left |
| Hard | 40s | earns the bonus for songs in a row, and leaves you harder letters |

## Sarvam models

Five Sarvam models run the game, all with one API key.

| Model | What it does here | When it runs |
|---|---|---|
| **Saaras v4** (speech to text) | Writes down what was sung in Latin letters, whatever the language | Every sung line. Typed lines skip it |
| **Sarvam 105B** (chat) | Decides if a line is a real song, one it's unsure of, or gibberish, and names the song if it's sure | Only when the song isn't on our list |
| **Sarvam Prism** (scoring) | Scores how likely a line is to be gibberish or just someone talking | Alongside 105B |
| **Bulbul v3** (text to speech) | Names the song, if we know it, and calls the next sound in the next player's language | After each accepted song |
| **Mayura v1** (translation) | Translates the note about a song for each language in the room | When the song has a note |

No model decides the letter. Code does that, so the same line always gets the same ruling.

If a model fails, the game carries on. Without Prism, 105B's verdict stands. Without 105B, a line can still count for 5 points. Without Mayura, the note stays in English.

## How it works

When someone sings:

1. **Saaras v4** writes the line in Latin letters, whatever the language.
2. **The first sound is checked** against the letter in play, and the song against those already sung.
3. **The song is looked up** in a list of 327. If it's there, no model is asked.
4. **If it isn't on the list,** Sarvam 105B looks for the song while Sarvam Prism scores the line for gibberish and plain talking.
5. **Bulbul v3** calls the next sound in the next player's language, and **Mayura v1** translates the note about the song.

A line that fails a check costs no points but ends a run of songs. The singer can try again until the clock runs out.

**Sounds and repeats are checked by code, not a model.** The rules are in [`phonetics.py`](backend/phonetics.py) and [`dedup.py`](backend/dedup.py), so the same line always gets the same ruling. Most of the work is in spelling: "baby" ends in B because its Y is only a vowel, "piya" ends in Y because there it isn't, and KH and K count as the same sound.

**The game is allowed to be unsure.** An early version could only answer real or fake, and on 33 studio clips in 11 languages it wrongly rejected 10. Letting it accept a song it doesn't know, for fewer points, brought that to 0. Prism was added after that test.

**Recordings aren't kept.** The server sends each one to Sarvam to be transcribed, passes it to the other players once, and doesn't store it. Rooms live in memory and disappear when the server restarts.

The backend is FastAPI with WebSockets, and the frontend is React 19 built with Vite. One server runs both.

## Getting started

You need Python 3.9 or newer and Node 20. You don't need a Sarvam key to look around: without one, the game runs in demo mode, where you type lines instead of singing.

```bash
git clone https://github.com/utkarsh8877/antakshri-ai.git
cd antakshri-ai

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

cd frontend && npm install && npm run build && cd ..
uvicorn backend.main:app --port 8000
```

Open http://localhost:8000. To try a room on your own, open its invite link in a second tab.

To sing for real, copy `.env.example` to `.env`, add a key from [Sarvam](https://www.sarvam.ai), set `MOCK_MODE=false` and restart the server.

### Configuration

| Variable | Default | Notes |
|---|---|---|
| `SARVAM_API_KEY` | none | needed for singing, voices, translation and song checks |
| `MOCK_MODE` | `true` | set to `false` to use Sarvam |
| `DAILY_SONG_LIMIT` | `2000` | most songs the whole site checks in a day; `0` for no cap |
| `SARVAM_STT_MODEL` | `saaras:v4` | speech to text |
| `SARVAM_TTS_MODEL` | `bulbul:v3` | voice |
| `SARVAM_TTS_SPEAKER` | `shubh` | the voice that calls the sounds |
| `SARVAM_CHAT_MODEL` | `sarvam-105b-conversations` | identifies songs that aren't on the list |
| `SARVAM_DECISION_MODEL` | `sarvam-prism` | scores gibberish and plain talking |
| `SARVAM_KEYTERMS` | `false` | suggests fitting titles to Saaras; in tests it then often wrote the wrong song |

## Development

For frontend work, leave the server running and start Vite in a second terminal. It serves http://localhost:5173 and reloads as you edit.

```bash
cd frontend && npm run dev
```

Run the backend tests from the root of the repo. They don't use a Sarvam key or any credit.

```bash
python -m unittest backend.test_engine backend.test_server
```

`backend/e2e_audio_test.py` and `backend/stress_audio_test.py` test with real audio, and do use Sarvam credit.

```
backend/
  main.py            HTTP and WebSocket endpoints
  game.py            rooms, turns, points and the clock
  phonetics.py       first and last sounds, letters in each script
  dedup.py           has this been sung already?
  songbank.py        finds songs, picks Bulbul's answers and hint songs
  sarvam_client.py   every call to Sarvam
  limits.py          rate limits and the daily cap
  songs.txt          the song list
frontend/src/        React app
tools/               scripts that find song clips and their last words
```

With the server running, the HTTP endpoints are documented at http://localhost:8000/docs. Live updates arrive over `/ws/{room_code}`.

## Deployment

The game is a single Docker container.

- **Render:** choose New, then Blueprint, pick your fork and enter `SARVAM_API_KEY`. [`render.yaml`](render.yaml) sets the rest.
- **Railway:** deploy the repo, then set `SARVAM_API_KEY` and `MOCK_MODE=false`.
- **Anywhere else:** build the [`Dockerfile`](Dockerfile), and set the same two variables.

Run one instance only. Rooms are kept in memory, so two copies of the server wouldn't see each other's players.

Each player gets 4 quick tries, then one every 5 seconds. There are looser limits for each network, which rely on the visitor address Render provides, or on a direct connection. Behind any other proxy, only the player limit and the daily cap apply.

## Known limitations

- Saaras heard no words in 5 of the 33 test clips: three Bengali, one Hindi and one Telugu.
- Those were studio recordings. Singing into a phone in a noisy room is harder, and hasn't been measured.
- The check for plain talking is cautious. On 195 test lines it stopped 18 of 40 spoken ones, and wrongly stopped 3 of 155 songs.
- A restart ends every game in progress and resets the rate limits.
- The live site is on Render's free plan, so the first visit after a quiet spell can take a while to load.

## Contributing

Bug reports and pull requests are welcome. If a song was misheard, include the "Heard" line from the screen and what was actually sung.

The easiest way to help is to add songs, which needs very little code. There are 327, and the smaller lists need them most: Odia has 12, Gujarati 14 and Kannada 18, against 93 in Hindi. Add one per line to [`backend/songs.txt`](backend/songs.txt), under its language:

```
Kabira | Yeh Jawaani Hai Deewani | 2013
```

Then find a clip for each new song, and the last words sung in it:

```bash
python tools/fetch_previews.py
pip install av numpy
python tools/find_endings.py     # uses your Sarvam key
```

The list holds titles only, never lyrics. Clips are iTunes previews.

For code changes, please run the tests before opening a pull request.

## Credits

Made by [utkarsh8877](https://github.com/utkarsh8877), [PranavSingla101](https://github.com/PranavSingla101) and [mitaliiiiii](https://github.com/mitaliiiiii) for the Sarvam Year-End Hackathon.
