# Antakshri AI — Multilingual Sarvam Party Game 🎤🎶

Play Antakshri across **any Indian language**! Friends join a live room, sing in Punjabi, Bengali, Hindi, Tamil, Telugu, Marathi, English (and more), and the game matches **sounds, not scripts**.

## Two Modes, One Engine
- **Group:** friends join with a room code and the AI hosts. It names each song, calls the next sound in the next player's language and gives hints.
- **Solo:** the AI is your opponent. It recognises your song, takes your last sound, plays a real song that starts with it (an iTunes preview of up to 15 seconds) and gives you the last sound heard in the clip. It answers in the language you sang in whenever it can.

## How Every Turn Works
1. **Hear (`saaras:v4`, `mode: "translit"`):** turns singing in any language into Latin letters and detects the language.
2. **Match the sound (plain Python, no LLM):** the last sound of one song must start the next. "Rowdy Ba**b**y" → "**B**rown Munde".
3. **No repeats (plain Python):** blocks the same title or the same line.
4. **Find the song:** checks our own list (`backend/songs.txt`) first, then asks `sarvam-105b-conversations`. `sarvam-prism` runs beside it and gives the probability that the line is gibberish. Only near-certain gibberish is rejected. A song the AI doesn't know, or can't check, counts for 5 points, and the host only names a song that is on the list or whose title was sung.
5. **Speak (`bulbul:v3`):** names the song and calls the next sound in the next player's language.
6. **Explain (`mayura:v1`):** hints and "What did they just sing?" cards appear in each player's language.

**Rules:** 10 points a song, +5 on a streak, −2 per hint, 60 seconds a turn (the clock pauses while you sing), first to 60 wins. In solo, if you pass or run out of time, Bulbul sings from your sound and takes the points. In a room, the sound resets once everyone passes. If the AI has no song left, you get 20 points.

**Add songs** in `backend/songs.txt`: one `title | film or artist | year` per line, under its language. Then run `python tools/fetch_previews.py` to find its audio clip, and `python tools/find_endings.py` to find the last word sung in it.

## Deploy Live (One-Click, 3 Minutes)

This repo ships as a **single Docker container** (React/Vite built + served by FastAPI with WebSockets on one HTTPS URL — zero CORS headaches).

### Option A: Render (Free Tier, Recommended)
1. Push this folder to a GitHub repo.
2. Go to [render.com](https://render.com) → **New → Blueprint** (or **New → Web Service → Docker**) and select your repo.
3. Set the environment variable:
   - `SARVAM_API_KEY` = your real Sarvam key
   - `MOCK_MODE` = `false` (already set in `render.yaml`)
4. Deploy! Render gives you a live `https://...onrender.com` URL with WebSockets (`wss://`) working out of the box.

### Option B: Railway
1. Push to GitHub → [railway.app](https://railway.app) → **New Project → Deploy from GitHub**.
2. Railway auto-detects `Dockerfile` and `railway.json`.
3. Add `SARVAM_API_KEY` and `MOCK_MODE=false` under **Variables**.
4. Generate a public domain under **Settings → Networking**.

---

## Run Locally

### 1. Add your Sarvam API Key (optional for demo mode)
```bash
cp .env.example .env
```
By default `MOCK_MODE=true` so you can test rooms, sounds, confetti, and the Punjabi → Bengali demo buttons without spending credits. To go live with your real mic + Saaras + Bulbul + Sarvam-105B:
```env
SARVAM_API_KEY=your_real_key_here
MOCK_MODE=false
```

### 2. Run the Backend
```bash
cd backend
pip install -r requirements.txt
cd ..
uvicorn backend.main:app --reload --port 8000
```

### 3. Run the Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Open a second tab to join the same room code as a friend!

### 4. Run Unit Tests
```bash
pip install httpx
python3 -m unittest backend.test_engine backend.test_server -v
```
