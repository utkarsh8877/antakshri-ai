# Antakshri AI — Multilingual Sarvam Party Game 🎤🎶

Play Antakshri across **any Indian language**! Friends join a live room, sing in Punjabi, Bengali, Hindi, Tamil, Telugu, Marathi, English (and more), and the game matches **sounds, not scripts**.

## How Every Turn Works (4 Gates)
1. **Hear (`saaras:v4`, `mode: "translit"`):** Converts singing from any language into Latin/English letters + auto-detects the language.
2. **Match Both Ends (100% deterministic code, NO LLM):**
   - Previous song's **last word** → sets the next sound (e.g., Punjabi *"rakhna"* → **`N`**).
   - Next song's **first word** → checked against target (e.g., Bengali *"nodi"* → **`N`** ✅, *"tumi"* → **`T`** ❌).
3. **No Repeats (deterministic dedup):** Rejects exact lyrics, fuzzy overlaps, and matching canonical song titles already sung in the room.
4. **Real Song Check (`sarvam-105b`):** Verifies it's a real song lyric (not random filler like *"na na"*). Never touches letter matching!
5. **Announce (`bulbul:v3`):** Speaks *"Ab N se gaao!"* in the next player's chosen language.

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
python3 -m unittest backend/test_engine.py -v
```
