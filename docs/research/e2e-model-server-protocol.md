# Model server wire protocol (for a stand-in server)

Issue: https://github.com/Victor1890/dundie/issues/80 (parent #79, blocks #82).
Sources, all read at branch `refactor/voice-avatar-call-engine`:

- `backend/app/call/relay.py` (client, authoritative for what the backend expects)
- `backend/duplex/server/protocol.h`, `serve.h`, `main.cpp`, `serve_test.cpp` (real server)
- `backend/app/call/router.py`, `backend/app/config.py` (how the relay is driven)
- `docs/specs/personaplex-integration.md` section 4, 5; `docs/adr/0001-...md`

The real server (`serve.h`) is the reference for behavior; the relay is the reference for tolerance.
A stand-in must match the server for everything the relay depends on.

## 1. Transport and framing

- Plain TCP, no WebSocket, no TLS. Server binds `127.0.0.1:4100` (`serve.h listen_local`, `main.cpp` default port 4100). Relay target: `DuplexConfig.host/port`, env `DUPLEX_PORT` (`config.py`).
- Frame: 1 byte type, 4 bytes big-endian payload length, payload (`protocol.h` header comment; `relay.py:_frame`, `_read_frame`).
- Types: START=1, AUDIO=2, END=3, READY=4, TEXT=5, BUSY=6, ERROR=7.
- Server rejects any frame with length > 64 KiB (`MAX_PAYLOAD`) by dropping the connection silently (`read_frame` returns false, no ERROR frame).
- Relay has no payload size cap on reads.

## 2. Handshake

1. Client connects. If the server is idle it sends nothing and waits.
2. Client sends `START` (1), payload UTF-8 JSON `{"voice": <str>, "prompt": <str>}` (`relay.py:104`). Default voice `VARF0`.
3. Server validates: `voice` required, 1 to 32 chars, ASCII alphanumeric only; otherwise `ERROR` payload `start: bad or missing voice` and close (`serve.h:401`). `prompt` optional. The server uses a naive JSON string scanner (handles `\" \\ \/ \n \r \t` only; `\uXXXX` returns false). A stand-in can use a real JSON parser; the relay's `json.dumps` default (`ensure_ascii=True`) emits `\uXXXX` for non-ASCII prompt characters, which the real server rejects. Not a concern for the stand-in.
4. Server calls `engine.begin` (real model: primes voice and prompt, "a few seconds", spec says 5 to 6 s). Failure: `ERROR` with message, then close (e.g. `unknown voice: X`).
5. Server sends `READY` (4), empty payload.
6. Relay waits for the first frame for `ready_timeout_s` = 30 s (`config.py`). Any frame that is not READY is treated as failure: payload decoded as the message, `busy = (kind == BUSY)`, relay closes (`relay.py:114-117`). Timeout or early EOF raises `DuplexError("model server did not become ready")`.

A stand-in may delay READY (to mimic 5 to 6 s) up to 30 s. `session_ready` reaches the browser only after READY (`router.py`).

## 3. Streaming phase

Client to server:
- `AUDIO` (2): exactly 7680 bytes = 1920 float32 little-endian samples, 24 kHz mono (80 ms). Anything else (wrong type or size) makes the real server send `ERROR` `audio: expected one 1920-sample float32 frame` and stop (`serve.h:414`).
- Relay sends one AUDIO frame every 80 ms, continuously, from READY until close, real mic data if buffered else 7680 zero bytes (`relay.py:_clock`). So the server sees a steady 12.5 frames/s even when the learner is silent.
- `END` (3), empty: ends the conversation. Sent best-effort in `relay.close()` before closing the socket.

Server to client:
- Real server answers each input frame with at most one output: when `engine.step` returns true it writes `AUDIO` (7680 bytes float32 LE 24 kHz mono), and if the step produced a word, a `TEXT` frame immediately after (`serve.h:421-422`). Output is paced by input (one out per in, lockstep), not on its own clock. A stand-in must do the same or emit on its own 80 ms clock; the relay tolerates either (it just reads).
- `TEXT` (5): payload is UTF-8 text of one token/word piece, not JSON. The real server converts SentencePiece `▁` (U+2581) to a space, so pieces carry leading spaces and may be sub-word fragments. Relay decodes with `errors="replace"`, forwards as `assistant_text`, and `UtteranceTracker.text` strips and joins words with single spaces (`relay.py:253-260`, `router.py on_text`).
- Output audio is passed to the browser unchanged (no resampling). Browser gets raw bytes via `send_bytes`.
- The relay does not validate output AUDIO size.

No frame exists for "speaking", "utterance", or VAD; those are derived by the backend (section 6).

## 4. Busy

- Server is single-conversation. A second TCP client gets `BUSY` (6), empty payload, then immediate close (`serve.h:457-461`). It does this on accept, before the client sends anything.
- The slot frees only after the previous conversation thread finishes `converse` and closes its fd (`busy=false` after close).
- Relay on `start()`: the first frame read is BUSY, so `DuplexError(busy=True)`; message is the payload, or `"model server error"` when empty (`relay.py:116`). Router maps busy to the browser `error` with `busy` (`router.py`; AGENTS.md: "A second connection gets `error` with `busy`").
- Mid-call BUSY or ERROR from the server ends the call: `_read` breaks and calls `on_end(reason)`, which sends an error to the browser and closes the WebSocket.

## 5. Health probe (`probe_model_server`)

- Opens a TCP connection with a 0.5 s timeout; failure to connect gives `down`.
- Then reads one frame with a 0.2 s timeout. Frame type BUSY gives `busy`. Timeout, EOF or OSError gives `up`. Any other frame type also gives `up`.
- Sends nothing and closes immediately. A stand-in must therefore: accept connection silently while idle (send nothing within 200 ms), and send BUSY immediately while a call is in progress.
- Side effect the stand-in must tolerate: the probe occupies the real server's single slot until its disconnect is seen. The real server answers a fresh client with BUSY if the probe's worker thread has not finished. A real server also waits in `read_frame` with a 10 s receive timeout (`SO_RCVTIMEO`), but a clean EOF returns at once. The relay mitigates this with the module global `_probing`: `DuplexRelay._connect` spins in 10 ms sleeps while a probe is in flight (`relay.py:122`). That flag is process-wide and only helps in-process; a stand-in sharing one slot should free it quickly on EOF.
- Note a subtle race: `busy` is cleared only after the worker thread closes the socket, after `join` of the previous worker on the next accept (`serve.h:462`).

## 6. Close behavior

Client side (`relay.close`): cancels clock and read tasks, writes `END`, closes the socket. Idempotent.

Server side:
- On `END` frame, EOF, malformed frame, oversize payload, or 10 s without receiving any bytes (recv timeout), `converse` exits, calls `engine.end()`, closes fd, frees the slot. No frame is sent back on END.
- Because the relay sends an AUDIO frame every 80 ms, the 10 s receive timeout only fires if the relay stops (e.g. blocked event loop).
- Server initiated close: on write failure or after sending ERROR. The relay's `_read` sees `IncompleteReadError`/`ConnectionError` and reason defaults to `"model server closed the connection"`, delivered through `on_end` unless `_closing` is set (a deliberate local close does not call `on_end`).
- `on_end` in the router sends a browser error and closes the WebSocket.
- The relay never reconnects mid-call; each call is a new connection.

## 7. Timing-sensitive parts of the relay

| Item | Value | Source | Why it matters for a stand-in |
|---|---|---|---|
| Input clock | one AUDIO per 80 ms, drift-compensated (`next_at += 0.08`); if behind by more than 80 ms it resyncs instead of bursting | `relay.py:145-163` | Stand-in can count ~12.5 frames/s as liveness. A stand-in that does not drain the socket stalls `drain()` and stops the clock. |
| Input buffer | cap 5 frames = 400 ms; oldest bytes dropped, `feed` returns False so the browser gets `overloaded` | `relay.py:27,136-143` | Drives the `overloaded` message; mic bursts larger than 400 ms trigger it. |
| Silence fill | zero frame when fewer than 7680 bytes are buffered | `relay.py:154-155` | Server sees continuous audio; a real mic frame boundary is not preserved. Browser chunks are 4096 samples (spec 5) re-sliced into 1920. |
| Ready timeout | 30 s | `config.py ready_timeout_s` | Max READY delay. |
| Connect retries | 5 attempts, 1 s apart, OSError only | `config.py`, `relay.py:124-134` | A stand-in can start up to about 5 s after the backend. Failure raises `cannot reach model server`. |
| Probe | connect 0.5 s, first frame 0.2 s | `relay.py:33,52` | Idle stand-in must stay silent for 0.2 s; busy one must send BUSY within 0.2 s. |
| Probe vs call | `_probing` global makes `_connect` wait | `relay.py:30,122` | Race source with a one-slot server. |
| Speaking detection | RMS of output frame >= 0.01 is speaking; 3 quiet frames (240 ms) to turn off | `relay.py:206-251` | Output audio needs amplitude above 0.01 RMS to flip `speaking` true; silence frames of zeros keep it false. |
| Utterance end | 1.0 s with no TEXT frame ends the utterance, emitting `full_response` with joined words; also flushed on call end | `relay.py:208,262-278` | A stand-in must pause text for over 1 s to get a `full_response`, and TEXT frames must carry non-whitespace. |
| Server recv timeout | 10 s | `serve.h:395` | Only relevant if the client stalls. |
| Output pacing | server writes output only in response to an input frame | `serve.h:413-423` | A stand-in in lockstep produces 12.5 out frames/s, same as real. |

Router-level limits (`call/limits.py`, config): 900 s time limit, 180 s silence limit, 60 s warning. Silence is detected from the learner's mic volume, not from the model server, so a stand-in does not influence it.

## 8. Minimal stand-in recipe

1. Listen on 127.0.0.1:4100. Allow one connection at a time; extra connections get `BUSY` frame then close.
2. Idle connection: send nothing. Read one frame; require type START; parse JSON `voice` (alphanumeric, at most 32) else ERROR and close.
3. Optionally sleep (0 to 30 s), send READY with empty payload.
4. Loop reading frames. END or EOF: close, free the slot. AUDIO with len != 7680: ERROR and close. Otherwise reply with one AUDIO frame of 7680 bytes float32 LE (RMS above 0.01 for "speaking", zeros otherwise) and, on chosen steps, a TEXT frame with a word piece (leading space acceptable).
5. To test `full_response`, leave more than 1 s between TEXT frames. To test busy, hold the slot and open a second connection. To test mid-call failure, send ERROR or close the socket.

The repo already carries a similar fake in `backend/tests/test_relay.py` (`FakeServer`: READY or BUSY reply, records frames with timestamps) and a C++ fake engine in `backend/duplex/server/serve_test.cpp`; reuse their framing helpers (`call.relay._frame`, `_read_frame`).

## 9. Open points / not verified

- Not run against a live GPU server; all facts come from source reading.
- `serve_test.cpp` was not read line by line; behavior above comes from `serve.h` and `protocol.h`.
- The model's actual per-step latency is unknown here; the spec only quotes 5 to 6 s startup.
