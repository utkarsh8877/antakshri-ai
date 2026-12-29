"""FastAPI + WebSocket server for Antakshari AI."""
from __future__ import annotations

import asyncio
import base64
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Literal, Optional, Set, Tuple

from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .game import LEVEL_SECONDS, GameManager, Player, Room
from .limits import DailyCap, RateLimiter, visitor_ip
from .sarvam_client import LANGUAGE_LABELS, SarvamClient

logger = logging.getLogger("antakshri")
MAX_AUDIO_BYTES = 5 * 1024 * 1024
MAX_REPLAY_SECONDS = 30
REPLAY_TYPES = {"audio/webm", "audio/mp4", "audio/ogg"}
REACTIONS = {"👏", "😂", "🔥", "❤️"}
REACTION_GAP_SECONDS = 0.15  # per player, so nobody can flood the room
AI_THINKING_SECONDS = 1.5
SEND_SECONDS = 15  # a phone that takes longer is dropped, and reconnects by itself

# Every checked song costs Sarvam credit. Friends on one Wi-Fi share an address, so those limits are loose.
player_songs = RateLimiter(burst=4, per_seconds=20)
network_songs = RateLimiter(burst=40, per_seconds=60)
network_rooms = RateLimiter(burst=30, per_seconds=10 * 60)
guess_tries = RateLimiter(burst=6, per_seconds=12)  # free, but each one searches the whole list
songs_today = DailyCap(int(os.getenv("DAILY_SONG_LIMIT") or 2000))

sarvam = SarvamClient()
manager = GameManager(sarvam)
_tasks: Set["asyncio.Task[Any]"] = set()


def run_later(coro: Any) -> None:
    """Run in the background, keeping a reference so the task isn't collected."""
    task = asyncio.create_task(coro)
    _tasks.add(task)
    task.add_done_callback(_finish_task)


def _finish_task(task: "asyncio.Task[Any]") -> None:
    _tasks.discard(task)
    if not task.cancelled() and task.exception():
        logger.error("Background task failed", exc_info=task.exception())


class ConnectionHub:
    def __init__(self) -> None:
        self.rooms: Dict[str, List[WebSocket]] = {}

    async def connect(self, room_code: str, ws: WebSocket) -> None:
        await ws.accept()
        self.rooms.setdefault(room_code, []).append(ws)

    def disconnect(self, room_code: str, ws: WebSocket) -> None:
        conns = self.rooms.get(room_code, [])
        if ws in conns:
            conns.remove(ws)
        if not conns:
            self.rooms.pop(room_code, None)

    async def broadcast(self, room_code: str, payload: Dict[str, Any]) -> None:
        """Send to every phone at once, so a slow one never holds up the others."""
        await asyncio.gather(*(self._send(room_code, ws, payload) for ws in list(self.rooms.get(room_code, []))))

    async def _send(self, room_code: str, ws: WebSocket, payload: Dict[str, Any]) -> None:
        try:
            await asyncio.wait_for(ws.send_json(payload), SEND_SECONDS)
        except Exception:
            self.disconnect(room_code, ws)
            run_later(self._close(ws))

    @staticmethod
    async def _close(ws: WebSocket) -> None:
        try:
            await ws.close(code=1011)
        except Exception:
            pass  # it had already gone


hub = ConnectionHub()


async def send_room(room: Room) -> None:
    await hub.broadcast(room.code, {"type": "room_update", "room": room.to_dict()})


async def publish(room: Room, result: Dict[str, Any], replay: Optional[Dict[str, Any]] = None) -> None:
    """Tell everyone about a turn, then start whatever follows from it."""
    await hub.broadcast(room.code, {"type": "turn_result", **result, "replay": replay})
    if result.get("song_id"):
        run_later(fill_song_card(room, result["song_id"]))
    if room.current_player and room.current_player.is_ai and not room.winner_id:
        run_later(ai_turn(room))


async def fill_song_card(room: Room, song_id: str) -> None:
    if await manager.add_song_card(room, song_id):
        await send_room(room)


async def ai_turn(room: Room) -> None:
    await asyncio.sleep(AI_THINKING_SECONDS)
    result = await manager.play_ai_turn(room)
    if result:
        await publish(room, result)


async def turn_clock() -> None:
    """Pass the mic when a turn runs out."""
    while True:
        await asyncio.sleep(1)
        for limiter in (player_songs, network_songs, network_rooms, guess_tries):
            limiter.tidy()
        for room in list(manager.rooms.values()):
            try:
                if manager.expired(room):
                    # Not awaited: a slow phone in one room must not stop the clock in the rest.
                    run_later(publish(room, manager.pass_turn(room, timed_out=True)))
            except Exception:
                logger.exception("Turn clock failed for a room")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    clock = asyncio.create_task(turn_clock())
    yield
    clock.cancel()


app = FastAPI(title="Antakshri AI — Multilingual Sarvam Party Game", version="2.0.0", lifespan=lifespan)


class CreateRoomRequest(BaseModel):
    host_name: str
    language_code: str = "hi-IN"
    avatar: Optional[str] = None
    mode: str = "group"
    level: str = "medium"


class JoinRoomRequest(BaseModel):
    player_name: str
    language_code: str = "hi-IN"
    avatar: Optional[str] = None


class ReactionRequest(BaseModel):
    emoji: str


class HintRequest(BaseModel):
    action: Literal["next", "another", "show"] = "next"


class GuessRequest(BaseModel):
    song: str


class SingTextRequest(BaseModel):
    translit_text: str
    language_code: str = "unknown"


def need_room(room_code: str) -> Room:
    room = manager.get_room(room_code)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found! Check the room code.")
    return room


def need_player(room_code: str, token: Optional[str]) -> Tuple[Room, Player]:
    """Players prove who they are with the private token they got on joining."""
    room = need_room(room_code)
    player = next((p for p in room.humans if token and p.token == token), None)
    if not player:
        raise HTTPException(status_code=403, detail="You're not in this room. Join again!")
    return room, player


def need_started(room_code: str, token: Optional[str]) -> Tuple[Room, Player]:
    room, player = need_player(room_code, token)
    if not room.started:
        raise HTTPException(status_code=409, detail="The game hasn't started yet.")
    return room, player


async def check_song_limits(room: Room, player: Player, request: Request) -> None:
    """Call this just before a song is checked, so tapping out of turn doesn't use up a try."""
    try:
        player_songs.check(player.token)
        network_songs.check(visitor_ip(request))
        songs_today.check()
    except HTTPException:
        if room.seconds_kept is not None:  # the clock was paused for this song
            manager.recording_over(room)
            await send_room(room)
        raise


def joined(room: Room, player: Player) -> Dict[str, Any]:
    return {
        "room": room.to_dict(), "player": player.to_dict(), "token": player.token,
        "guess": room.guesses.get(player.id),
    }


@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {"ok": True, "sarvam": sarvam.status, "languages": LANGUAGE_LABELS, "songs": len(manager.bank.songs)}


@app.post("/api/rooms")
async def create_room(body: CreateRoomRequest, request: Request) -> Dict[str, Any]:
    if body.mode not in ("group", "solo"):
        raise HTTPException(status_code=422, detail="Mode must be group or solo")
    if body.level not in LEVEL_SECONDS:
        raise HTTPException(status_code=422, detail="Level must be easy, medium or hard")
    network_rooms.check(visitor_ip(request))
    return joined(*manager.create_room(body.host_name, body.language_code, body.avatar, body.mode, body.level))


@app.get("/api/rooms/{room_code}")
async def get_room(room_code: str, x_player_token: Optional[str] = Header(None)) -> Dict[str, Any]:
    if x_player_token:
        return joined(*need_player(room_code, x_player_token))
    return {"room": need_room(room_code).to_dict()}


@app.post("/api/rooms/{room_code}/join")
async def join_room(room_code: str, body: JoinRoomRequest) -> Dict[str, Any]:
    need_room(room_code)
    room, player = manager.join_room(room_code, body.player_name, body.language_code, body.avatar)
    if not room or not player:
        raise HTTPException(status_code=409, detail="This room is full or is a solo game.")
    await send_room(room)
    return joined(room, player)


@app.post("/api/rooms/{room_code}/start")
async def start_game(room_code: str, x_player_token: Optional[str] = Header(None)) -> Dict[str, Any]:
    room, player = need_player(room_code, x_player_token)
    if room.humans[0] is not player:
        raise HTTPException(status_code=403, detail="Only the host can start the game.")
    manager.start(room)
    await send_room(room)
    return {"ok": True}


@app.post("/api/rooms/{room_code}/leave")
async def leave_room(room_code: str, x_player_token: Optional[str] = Header(None)) -> Dict[str, Any]:
    room, player = need_player(room_code, x_player_token)
    manager.leave_room(room, player)
    await send_room(room)
    return {"ok": True}


@app.post("/api/rooms/{room_code}/sing-text")
async def sing_text(
    room_code: str, body: SingTextRequest, request: Request, x_player_token: Optional[str] = Header(None)
) -> Dict[str, Any]:
    room, player = need_started(room_code, x_player_token)
    if room.current_player is player and not room.busy and not room.winner_id:
        await check_song_limits(room, player, request)
    result = await manager.process_turn(room, player, body.translit_text, body.language_code)
    await publish_turn(room, result)
    return result


@app.post("/api/rooms/{room_code}/recording")
async def recording(room_code: str, x_player_token: Optional[str] = Header(None)) -> Dict[str, Any]:
    room, player = need_started(room_code, x_player_token)
    manager.recording(room, player)
    if room.current_player is player:
        # Every other phone must go quiet too, or the singer's mic hears Bulbul or the last song from it.
        await hub.broadcast(room.code, {"type": "singing", "room": room.to_dict()})
    return {"ok": True}


@app.post("/api/rooms/{room_code}/sing-audio")
async def sing_audio(
    room_code: str,
    request: Request,
    language_code: str = Form("unknown"),
    seconds: float = Form(0),
    audio: UploadFile = File(...),
    x_player_token: Optional[str] = Header(None),
) -> Dict[str, Any]:
    room, player = need_started(room_code, x_player_token)

    def failed(message: str) -> Dict[str, Any]:
        return {"accepted": False, "gate_failed": "audio", "message": message, "room": room.to_dict()}

    if room.current_player is not player or room.busy:
        return failed("Hold the mic! It's not your turn yet.")
    await check_song_limits(room, player, request)

    content_type = (audio.content_type or "audio/webm").split(";")[0]
    problem = ""
    room.busy = True  # stops the clock while Saaras listens, any second upload, and new guesses
    run_later(hub.broadcast(room.code, {"type": "checking"}))
    try:
        audio_bytes = await audio.read(MAX_AUDIO_BYTES + 1)
        if len(audio_bytes) > MAX_AUDIO_BYTES:
            problem = "That recording is too big. Sing one short line."
        else:
            stt = await sarvam.transcribe_audio(
                audio_bytes=audio_bytes,
                filename=audio.filename or "singing.webm",
                content_type=content_type,
                language_code=language_code or "unknown",
                keyterms=manager.bank.titles_for(room.target_sound),
            )
    except Exception as exc:
        logger.warning("Saaras failed: %s: %s", type(exc).__name__, exc)
        problem = "Saaras couldn't process that recording. Try again!"
    finally:
        room.busy = False
        manager.recording_over(room)
    if problem:
        run_later(send_room(room))  # the singer tries again, so guesses are open again
        return failed(problem)

    if stt.get("error") and not stt.get("transcript"):
        run_later(send_room(room))
        return failed(stt["error"])
    result = await manager.process_turn(room, player, stt.get("transcript", ""), stt.get("language_code", language_code))
    replay = make_replay(room, result, audio_bytes, content_type, seconds)
    if replay and result["accepted"] and room.turn_deadline:
        room.turn_deadline += replay["seconds"]  # the next player listens first
        result["room"] = room.to_dict()
    await publish_turn(room, result, replay)
    return result


def make_replay(
    room: Room, result: Dict[str, Any], audio: bytes, content_type: str, seconds: float
) -> Optional[Dict[str, Any]]:
    """The singing itself, for friends to hear. It is sent once and never stored."""
    if len(room.humans) < 2 or content_type not in REPLAY_TYPES or not 0 < seconds < float("inf"):
        return None
    if not result["accepted"] and result.get("gate_failed") not in ("sound_match", "duplicate", "real_song"):
        return None  # no words were heard, or it wasn't a turn at all
    return {
        "audio_base64": base64.b64encode(audio).decode(),
        "type": content_type,
        "seconds": round(min(seconds, MAX_REPLAY_SECONDS), 1),
    }


async def publish_turn(room: Room, result: Dict[str, Any], replay: Optional[Dict[str, Any]] = None) -> None:
    # Someone tapping out of turn is their own problem, not news for the room.
    if result.get("gate_failed") not in ("turn", "busy", "finished"):
        await publish(room, result, replay)


@app.post("/api/rooms/{room_code}/react")
async def react(room_code: str, body: ReactionRequest, x_player_token: Optional[str] = Header(None)) -> Dict[str, Any]:
    room, player = need_player(room_code, x_player_token)
    if body.emoji not in REACTIONS:
        raise HTTPException(status_code=422, detail="Pick one of the reactions on screen.")
    now = time.monotonic()
    if now - player.reacted_at >= REACTION_GAP_SECONDS:
        player.reacted_at = now
        await hub.broadcast(room.code, {"type": "reaction", "emoji": body.emoji, "name": player.name})
    return {"ok": True}


@app.post("/api/rooms/{room_code}/guess")
async def guess(room_code: str, body: GuessRequest, x_player_token: Optional[str] = Header(None)) -> Dict[str, Any]:
    room, player = need_started(room_code, x_player_token)
    guess_tries.check(player.token)
    result = manager.guess(room, player, body.song)
    if result["ok"]:
        await send_room(room)
    return result


@app.post("/api/rooms/{room_code}/hint")
async def hint(room_code: str, body: HintRequest, x_player_token: Optional[str] = Header(None)) -> Dict[str, Any]:
    room, player = need_started(room_code, x_player_token)
    result = manager.give_hint(room, player, body.action)
    await send_room(room)
    return result


@app.post("/api/rooms/{room_code}/skip")
async def skip_turn(room_code: str, x_player_token: Optional[str] = Header(None)) -> Dict[str, Any]:
    room, player = need_started(room_code, x_player_token)
    # The host may also move things along if someone goes quiet before the clock starts.
    if room.current_player is not player and room.humans[0] is not player:
        raise HTTPException(status_code=403, detail="Only the player on the mic can pass.")
    if room.busy or room.winner_id or room.current_player.is_ai:
        raise HTTPException(status_code=409, detail="Can't pass right now.")
    if room.mode == "solo":
        player_songs.check(player.token)  # Bulbul sings next, and its voice costs credit too
    result = manager.pass_turn(room)
    await publish(room, result)
    return result


@app.post("/api/rooms/{room_code}/restart")
async def restart(room_code: str, x_player_token: Optional[str] = Header(None)) -> Dict[str, Any]:
    room, _ = need_player(room_code, x_player_token)
    if not room.winner_id:
        raise HTTPException(status_code=409, detail="Finish this game first!")
    result = manager.restart(room)
    await publish(room, result)
    return result


@app.websocket("/ws/{room_code}")
async def room_ws(ws: WebSocket, room_code: str) -> None:
    room = manager.get_room(room_code)
    if not room:
        await ws.close(code=1008)
        return
    await hub.connect(room.code, ws)
    try:
        await ws.send_json({"type": "room_update", "room": room.to_dict()})
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect(room.code, ws)


# Serve the built React frontend from the same service (single URL, no CORS needed).
FRONTEND_DIST = (Path(__file__).resolve().parent.parent / "frontend" / "dist").resolve()
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


def page(path: Path) -> FileResponse:
    # Without this a browser may go on showing the old game after an update. "no-cache" means check first.
    return FileResponse(str(path), headers={"Cache-Control": "no-cache"} if path.suffix == ".html" else None)


@app.api_route("/{full_path:path}", methods=["GET", "HEAD"])  # some link previews ask with HEAD first
def serve_spa(full_path: str) -> Any:
    if full_path.startswith(("api/", "ws/")):
        raise HTTPException(status_code=404, detail="Not found")
    candidate = (FRONTEND_DIST / full_path).resolve()
    # "../" in the URL must never reach files outside the built site.
    if FRONTEND_DIST in candidate.parents and candidate.is_file():
        return page(candidate)
    index_file = FRONTEND_DIST / "index.html"
    if index_file.is_file():
        return page(index_file)
    return {"ok": True, "message": "Antakshri AI API is running. Build frontend/dist to serve the UI."}
