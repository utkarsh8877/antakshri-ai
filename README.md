# Antakshri AI

Antakshari is the game Indian families play on long journeys: you sing a song, and whoever is next has to sing one that starts with the sound yours ended on. This version runs in the browser, listens to you sing, and lets everyone use a different language.

**[Play it at antakshri-ai.onrender.com](https://antakshri-ai.onrender.com)**. There is nothing to sign up for.

![Three phones in the same room. Riya sang Kabira, so the next song starts with R, shown in Devanagari, Gurmukhi and Tamil script.](docs/one-room-three-scripts.png)

*One room, three phones. Riya sang "Kabira", so Simran needs a song that starts with R. Each player sees the letter in their own script.*

Create a room and send the invite link to up to nine friends. When you tap Start, every screen counts 3, 2, 1 together. Or play solo against Bulbul, who answers with a clip of a real song.

## What happens when you sing

Say Riya sings "Kabira" and Simran, who chose Punjabi, is next.

1. **Saaras v4** turns the singing into Latin letters, whatever the language: `Kabira Kabira`.
2. **Python** takes the first and last sounds. It starts with K and ends with R. If the room had been waiting for a different sound, the turn would stop here.
3. **Python** checks that nobody has already sung it.
4. The line is looked up in a list of 327 songs. "Kabira" is there, so no model is asked. If it weren't, **Sarvam 105B** would look for the song while **Sarvam Prism** scored how likely the line is to be gibberish or just someone talking.
5. **Bulbul v3** says "Kabira! Hun R ton gaao!" to the room, in Punjabi because Simran is next.
6. **Mayura v1** translates the "What did they just sing?" card for each player.

In a room, your friends can't hear you while you record, so they guess which song you'll pick. Then they hear your recording and can send 👏 😂 🔥 ❤️ while it plays. The next player's clock waits until it's over. If anyone guessed, the title stays hidden until the recording ends. Recordings are passed on once and not stored by the game. If you're all sitting together, tap "Stop replays" on each phone.

### The referee isn't an AI

Steps 2 and 3 are ordinary code, in [`phonetics.py`](backend/phonetics.py) and [`dedup.py`](backend/dedup.py). The same line always gets the same ruling, and you can read why.

Most of the work there is in spelling. "Baby" ends in B, because the Y is only a vowel. "Piya" ends in Y, because there it isn't. KH and K count as the same sound, since people rarely agree on which one they heard. The *zh* in "Tamizh" counts as L.

### Letting it say "not sure"

The first song check could only answer real or fake. I ran it on 33 studio clips in 11 languages and it called 10 of them fake, Kabira included.

Now it can also say it doesn't know. Those songs are accepted for 5 points instead of 10, and only a line that is almost certainly gibberish or plain talking gets rejected. On the same 33 clips, wrong rejections went from 10 to 0. (Prism was added after that test.)

## Rules

| | |
|---|---|
| A song | 10 points |
| A song the game can't confirm | 5 points |
| Each song after your first in a row | 5 extra |
| A hint | costs 2, up to 3 a turn: the album cover, then a clip of the song (the clock waits), then the title |
| Changing the hint song | free, once a turn |
| Guessing a friend's song | 5 points if you're right, 1 for another song on the list that fits the letter. You can't reach 60 on a guess |
| Time | 60 seconds, paused while you sing (90 on easy, 40 on hard) |
| Leaving Bulbul with no song | 20 points |
| Winning | first to 60 |

Solo has three levels:

- **Easy:** Bulbul can't think of a song about 3 turns in 10, and then you may sing anything. It leaves you friendlier letters.
- **Medium:** Bulbul answers every time, as long as it has a song left.
- **Hard:** Bulbul also earns the 5 extra points for songs in a row, and leaves you nastier letters.

If you pass in solo, Bulbul takes your sound and the points. In a room, the sound resets once everyone has passed.

## Run it on your machine

You need Python 3.9 or newer and Node 20. You don't need a Sarvam key to look around: without one the game starts in demo mode, where the mic is off and you type lines instead.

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

**To sing for real**, copy `.env.example` to `.env`, add your key from [Sarvam](https://www.sarvam.ai), set `MOCK_MODE=false` and restart.

**To work on the frontend**, keep the server running and start `npm run dev` inside `frontend/`. It serves http://localhost:5173 and reloads as you edit.

**To run the tests:**

```bash
python -m unittest backend.test_engine backend.test_server
```

## Put it online

The whole game is one Docker container. On [Render](https://render.com), choose New, then Blueprint, pick your fork and paste in `SARVAM_API_KEY`; [`render.yaml`](render.yaml) sets the rest. On [Railway](https://railway.app), deploy the repo and set `SARVAM_API_KEY` and `MOCK_MODE=false` yourself.

Run a single instance. Rooms are kept in memory, so two copies of the server wouldn't see each other's players.

To protect your Sarvam credit, each player gets 4 quick tries and then one every 5 seconds, and the whole site checks at most 2,000 songs a day. Set `DAILY_SONG_LIMIT` to change the daily number, or to `0` for no cap.

## Add songs

Songs live in [`backend/songs.txt`](backend/songs.txt), one per line under their language:

```
Kabira | Yeh Jawaani Hai Deewani | 2013
```

Then find a clip for each new song, and the last words sung in it:

```bash
python tools/fetch_previews.py
pip install av numpy
python tools/find_endings.py     # uses your Sarvam key
```

Only titles are stored, never lyrics. Clips are iTunes previews.

Hindi has 93 songs and Odia has 12, so the smaller lists are where help counts most. Some have gaps: Malayalam has nothing starting with R or Y, Marathi has no B, Gujarati has no L, Odia has no P, and Bengali has no CH or V.

## Known problems

- In that 33-clip test, Saaras heard no words at all in 5 clips: three Bengali, one Hindi and one Telugu.
- The test used studio recordings. Singing into a phone in a noisy room is harder, and I haven't measured it.
- Restarting the server ends every game in progress.
- The live site is on Render's free plan, so the first visit after a quiet spell can take a while to load.

## Where things are

```
backend/
  game.py            rooms, turns, points and the clock
  phonetics.py       first and last sounds, letters in each script
  dedup.py           has this been sung already?
  songbank.py        finds songs, picks Bulbul's answers and hint songs
  sarvam_client.py   every call to Sarvam
  main.py            HTTP and WebSocket endpoints
  limits.py          stops one person using up the Sarvam credit
frontend/src/        React app
tools/               scripts that find song clips and their last words
```

Built for the Sarvam Year-End Hackathon.
