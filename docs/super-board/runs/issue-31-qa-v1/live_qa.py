"""Live QA for #31 AC4/AC5: scripted learner speech through the browser WebSocket to real PersonaPlex."""
import asyncio, json, struct, sys, time, wave, array, math, urllib.request
import websockets

HTTP = "http://127.0.0.1:4000/api/sessions"
WS = "ws://127.0.0.1:4000/ws/transcriptions?session_id="
CHUNK = 4096 * 4  # browser: float32, 24 kHz, 4096-sample chunks
FRAME = 1920 * 4  # 80 ms
THR = 0.01        # RMS threshold for "Emma is speaking"
here = sys.path[0]

def load(n): return open(f"{here}/{n}.f32", "rb").read()
def rms(b):
    a = array.array("f"); a.frombytes(b[: len(b) // 4 * 4])
    return math.sqrt(sum(x * x for x in a) / max(len(a), 1)) if a else 0.0

class Call:
    def __init__(s): s.out = []; s.texts = []; s.t0 = None; s.ready_s = None; s.msgs = []; s.stop = False
    async def open(s):
        sid = json.load(urllib.request.urlopen(urllib.request.Request(HTTP, method="POST")))["session_id"]
        s.t0 = time.monotonic()
        s.ws = await websockets.connect(WS + sid, max_size=None)
        s.rx = asyncio.create_task(s._rx())
        while s.ready_s is None: await asyncio.sleep(0.05)
    async def _rx(s):
        try:
            async for m in s.ws:
                t = time.monotonic() - s.t0
                if isinstance(m, bytes): s.out.append((t, rms(m), m))
                else:
                    j = json.loads(m); s.msgs.append((t, j))
                    if j.get("type") == "session_ready": s.ready_s = t
                    if j.get("type") == "assistant_text": s.texts.append((t, j["text"]))
        except Exception as e: s.msgs.append((time.monotonic() - s.t0, {"type": "rx_closed", "err": repr(e)}))
    async def send(s, pcm):  # real-time pace
        for i in range(0, len(pcm), CHUNK):
            c = pcm[i : i + CHUNK]
            await s.ws.send(c); await asyncio.sleep(len(c) / 4 / 24000)
    async def silence(s, secs):
        for _ in range(int(secs * 24000 / 4096)):
            await s.ws.send(bytes(CHUNK)); await asyncio.sleep(4096 / 24000)
    def speaking_at(s, t0, t1):
        return [r for t, r, _ in s.out if t0 <= t < t1]
    async def close(s):
        await s.ws.close(); s.rx.cancel()
    def wav(s, path):
        w = wave.open(path, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
        for _, _, b in s.out:
            a = array.array("f"); a.frombytes(b); w.writeframes(array.array("h", [max(-32768, min(32767, int(x * 32767))) for x in a]).tobytes())
        w.close()

async def ac4():
    c = Call(); await c.open()
    t_send = time.monotonic() - c.t0
    await c.send(load("greet")); await c.silence(12)
    loud = [(t, r) for t, r, _ in c.out if r > THR and t > t_send]
    c.wav(f"{here}/ac4-emma-reply.wav")
    res = {"ac": 4, "session_ready_s": round(c.ready_s, 2), "frames_back": len(c.out), "loud_frames": len(loud),
           "first_loud_s_after_send": round(loud[0][0] - t_send, 2) if loud else None,
           "text": "".join(t for _, t in c.texts), "pass": len(loud) >= 10}
    await c.close(); return res

async def ac5(n):
    c = Call(); await c.open()
    await c.send(load("greet"))
    # wait until Emma is clearly speaking (>=1 s of loud frames within the last 1.2 s)
    deadline = time.monotonic() + 20; started = None
    while time.monotonic() < deadline:
        now = time.monotonic() - c.t0
        recent = [r for t, r, _ in c.out if now - 1.2 <= t]
        if len(recent) >= 12 and sum(r > THR for r in recent) >= 10: started = now; break
        await c.ws.send(bytes(CHUNK)); await asyncio.sleep(4096 / 24000)
    if started is None:
        c.wav(f"{here}/ac5-run{n}.wav"); await c.close()
        return {"ac": 5, "run": n, "pass": False, "why": "Emma never started speaking", "text": "".join(t for _, t in c.texts)}
    t_over = time.monotonic() - c.t0
    over = asyncio.create_task(c.send(load("interrupt")))
    await asyncio.sleep(0.01)
    await over; await c.silence(3)
    # Emma stopped = first 480 ms window (6 frames) after onset with all RMS < THR
    after = [(t, r) for t, r, _ in c.out if t >= t_over]
    stop_t = None
    for i in range(len(after) - 6):
        if all(r < THR for _, r in after[i : i + 6]): stop_t = after[i][0] - t_over; break
    # frames within 400 ms after onset also reveals an immediate stop
    c.wav(f"{here}/ac5-run{n}.wav")
    res = {"ac": 5, "run": n, "emma_speaking_for_s_before": round(t_over - started + 1.2, 2),
           "stopped_after_onset_s": None if stop_t is None else round(stop_t, 2),
           "pass": stop_t is not None and stop_t <= 3.0, "text": "".join(t for _, t in c.texts)[:300]}
    await c.close(); return res

async def main():
    results = [await ac4()]; print(json.dumps(results[-1]), flush=True); await asyncio.sleep(2)
    for n in (1, 2, 3):
        results.append(await ac5(n)); print(json.dumps(results[-1]), flush=True); await asyncio.sleep(2)
    json.dump(results, open(f"{here}/results.json", "w"), indent=2)
asyncio.run(main())
