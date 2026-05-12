import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter(prefix="/ws", tags=["signaling"])

def build_mirror_answer(offer_sdp: str):
    # Mimics the Node.js SDP mirror logic
    lines = offer_sdp.splitlines()
    new_lines = []
    for line in lines:
        if line.startswith("o="):
            new_lines.append("o=mock 2 2 IN IP4 127.0.0.1")
        elif "a=sendrecv" in line:
            new_lines.append(line.replace("a=sendrecv", "a=recvonly"))
        elif "a=sendonly" in line:
            new_lines.append(line.replace("a=sendonly", "a=recvonly"))
        else:
            new_lines.append(line)
    return "\r\n".join(new_lines)

async def fire_transcripts(websocket: WebSocket, session_id: str):
    partials = ["Hola", "Hola cómo", "Hola cómo estás"]
    for i, text in enumerate(partials):
        await asyncio.sleep(0.6)
        await websocket.send_json({
            "type": "transcript.partial",
            "text": text,
            "seq": i,
            "sessionId": session_id
        })
    
    await asyncio.sleep(0.6)
    await websocket.send_json({
        "type": "transcript.final",
        "text": "Hola cómo estás",
        "sessionId": session_id
    })

@router.websocket("/webrtc-signaling")
async def signaling_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            session_id = data.get("sessionId")

            if msg_type == "webrtc.offer":
                answer_sdp = build_mirror_answer(data.get("sdp", ""))
                await websocket.send_json({
                    "type": "webrtc.answer",
                    "sdp": answer_sdp,
                    "sessionId": session_id
                })
                # Trigger the fake transcription sequence
                asyncio.create_task(fire_transcripts(websocket, session_id))

            elif msg_type == "webrtc.ice":
                # Mock ICE acknowledgment
                pass

    except WebSocketDisconnect:
        print("Client disconnected from signaling")
