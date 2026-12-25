"""FastAPI + WebSocket server for Antakshari AI."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .game import GameManager
from .sarvam_client import LANGUAGE_LABELS, SarvamClient

app = FastAPI(title="Antakshri AI — Multilingual Sarvam Party Game", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

sarvam = SarvamClient()
manager = GameManager(sarvam)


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

    async def broadcast(self, room_code: str, payload: Dict[str, Any]) -> None:
        dead: List[WebSocket] = []
        for ws in self.rooms.get(room_code, []):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(room_code, ws)


hub = ConnectionHub()


class CreateRoomRequest(BaseModel):
    host_name: str
    language_code: str = "hi-IN"
    avatar: Optional[str] = None


class JoinRoomRequest(BaseModel):
    player_name: str
    language_code: str = "hi-IN"
    avatar: Optional[str] = None


class SingTextRequest(BaseModel):
    player_id: str
    translit_text: str
    language_code: str = "unknown"


@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {
        "ok": True,
        "sarvam": sarvam.status,
        "languages": LANGUAGE_LABELS,
    }


@app.post("/api/rooms")
def create_room(body: CreateRoomRequest) -> Dict[str, Any]:
    room, host = manager.create_room(body.host_name, body.language_code, body.avatar)
    return {
        "room": room.to_dict(),
        "player": host.to_dict(),
    }


@app.get("/api/rooms/{room_code}")
def get_room(room_code: str) -> Dict[str, Any]:
    room = manager.get_room(room_code)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    return {"room": room.to_dict()}


@app.post("/api/rooms/{room_code}/join")
async def join_room(room_code: str, body: JoinRoomRequest) -> Dict[str, Any]:
    room, player = manager.join_room(room_code, body.player_name, body.language_code, body.avatar)
    if not room or not player:
        raise HTTPException(status_code=404, detail="Room not found! Check the room code.")
    payload = {"type": "room_update", "room": room.to_dict()}
    await hub.broadcast(room.code, payload)
    return {"room": room.to_dict(), "player": player.to_dict()}


@app.post("/api/rooms/{room_code}/sing-text")
async def sing_text(room_code: str, body: SingTextRequest) -> Dict[str, Any]:
    room = manager.get_room(room_code)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    player = room.find_player(body.player_id)
    if not player:
        raise HTTPException(status_code=404, detail="Player not found in room")

    result = await manager.process_turn(
        room=room,
        player=player,
        translit_text=body.translit_text,
        detected_language=body.language_code,
    )
    await hub.broadcast(room.code, {"type": "turn_result", **result})
    return result


@app.post("/api/rooms/{room_code}/sing-audio")
async def sing_audio(
    room_code: str,
    player_id: str = Form(...),
    language_code: str = Form("unknown"),
    audio: UploadFile = File(...),
) -> Dict[str, Any]:
    room = manager.get_room(room_code)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    player = room.find_player(player_id)
    if not player:
        raise HTTPException(status_code=404, detail="Player not found in room")

    audio_bytes = await audio.read()
    stt = await sarvam.transcribe_audio(
        audio_bytes=audio_bytes,
        filename=audio.filename or "singing.webm",
        content_type=audio.content_type or "audio/webm",
        language_code=language_code or "unknown",
    )

    if stt.get("error") and not stt.get("transcript"):
        return {
            "accepted": False,
            "gate_failed": "mock_audio",
            "message": stt["error"],
            "room": room.to_dict(),
        }

    result = await manager.process_turn(
        room=room,
        player=player,
        translit_text=stt.get("transcript", ""),
        detected_language=stt.get("language_code", language_code),
    )
    await hub.broadcast(room.code, {"type": "turn_result", **result})
    return result


@app.post("/api/rooms/{room_code}/skip")
async def skip_turn(room_code: str) -> Dict[str, Any]:
    room = manager.get_room(room_code)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    result = manager.skip_turn(room)
    await hub.broadcast(room.code, {"type": "turn_result", **result})
    return result


@app.websocket("/ws/{room_code}")
async def room_ws(ws: WebSocket, room_code: str) -> None:
    room = manager.get_room(room_code)
    if not room:
        await ws.close(code=1008)
        return
    await hub.connect(room.code, ws)
    await ws.send_json({"type": "room_update", "room": room.to_dict()})
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(room.code, ws)


# Serve built React frontend from the same service in production (single URL + zero CORS issues).
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str) -> Any:
    if full_path.startswith(("api/", "ws/")):
        raise HTTPException(status_code=404, detail="Not found")
    candidate = FRONTEND_DIST / full_path
    if full_path and candidate.is_file():
        return FileResponse(str(candidate))
    index_file = FRONTEND_DIST / "index.html"
    if index_file.is_file():
        return FileResponse(str(index_file))
    return {"ok": True, "message": "Antakshri AI API is running. Build frontend/dist to serve the UI."}
