"""PROTOTYPE, throwaway. Does a phrase rule on Whisper's text catch lookup requests? (#184)

    uv run python scripts/phrase_rule.py record   # page on :4180, 8 searches
    uv run python scripts/phrase_rule.py score    # score the saved recordings again
    uv run python scripts/phrase_rule.py text F   # every line of F the rule would start on

Recordings stay in scripts/recordings/ (git-ignored). Nothing is sent anywhere.
"""

import json
import re
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "app"))
from call import transcript  # noqa: E402
from call.transcript import SAMPLE_RATE, UtteranceDetector, transcribe_cpu  # noqa: E402

HERE = Path(__file__).parent / "recordings"

# ---- the rule -------------------------------------------------------------------------------
# A lookup starts when the learner ASKS (an ask, or the verb opens the sentence) + a search verb.
ASK = (
    r"(?:(?:can|could|would|will|can't|couldn't) you(?: mind)?|please|do you mind|"
    r"i(?: want|'d like| would like| need) you to|let's|try to|go and|help me(?: to)?)"
)
FILL = r"(?: (?:please|just|quickly|maybe|also|try to|go and|help me(?: to)?|to))*"
WEB = r"(?:online|on (?:the )?(?:web|internet|google))"
VERB = (
    r"(?:look(?:ing)?(?: (?:it|that|this|them))? up|lookup|googl(?:e|ing)(?! talk)|"
    rf"search(?:ing)?(?: (?:it|that|this|{WEB}|the (?:web|internet)|google))*|"
    r"(?:do|make|run) an?(?: \w+)? search|"
    r"find(?:ing)? (?:me )?(?:some |any |the )?(?:latest |recent )?(?:news|information|info)|"
    r"(?:find(?:ing)? out|check(?:ing)?)(?= (?:who|what|when|where|which|how|if|whether)\b)|"
    rf"(?:check|look|find|see)(?: \w+){{0,6}}? {WEB})"
)
OPEN = r"(?:(?:hey|hi|ok|okay|so|and|but|well|um|uh|yes|yeah|eimy|amy|aimee|emmy),? )*"
RULE = re.compile(rf"(?:\b{ASK}{FILL}|(?:^|[.?!,] ){OPEN}) ?{VERB}\b", re.I)
LEAD = re.compile(r"^(?:for|about|on|up|online|please|me|and|to|tell|see|if|[,.:?! ])+\b", re.I)


def rule(text: str) -> str | None:
    """The search query, "" when the request names no subject, None when it is no request."""
    text = text.replace("’", "'")
    m = RULE.search(text)
    if not m:
        return None
    after = LEAD.sub("", text[m.end() :]).strip(" ,.?!")
    before = text[: m.start()].strip(" ,.?!")
    return after if len(after.split()) >= 2 else f"{before} {after}".strip()


# Round 2: one fixed phrase that the learner is taught, and a longer wait for the subject.
FIXED = re.compile(r"\bsearch for\b[ ,.:]*", re.I)


def fixed(text: str) -> str | None:
    """The words after "search for", None when the phrase is not there."""
    m = FIXED.search(text)
    return text[m.end() :].strip(" ,.?!") if m else None


# ---- the situations -------------------------------------------------------------------------
ASKS = [
    "You want to know who won a football match yesterday. Ask Eimy to search for it.",
    "You want tomorrow's weather in your city. Ask her to check the internet.",
    "You want the price of a new phone. Ask her to look for it.",
    "You want to know when a film comes out. Ask politely.",
    "You want to know the newest version of a programming language. Ask quickly, few words.",
    "You want to know when a museum opens. Ask as you would ask a friend.",
    "First ask a question about a famous person. Then, in the same breath, ask her to look it up.",
    "Ask her to find some news about AI.",
    "Start asking, stop to think for a second in the middle, then finish the request.",
    "Eimy just said she does not know the answer. Tell her to look it up, without the subject.",
    "Ask her to google something you are curious about.",
    "Ask for a lookup in any way we have not used yet.",
]
CHATS = [
    "Say what you did today.",
    "Tell her you searched for something at work and did not find it.",
    "Say that you usually google errors when you program.",
    "Say what you are looking for in a new job.",
    "Tell her you looked up a word yesterday.",
    "Say if you think AI will change how people work.",
    "Ask Eimy what she thinks about working from home.",
    "Ask Eimy to repeat what she said.",
    "Ask Eimy what a word means.",
    "Ask Eimy to correct your last sentence.",
    "Say you are looking forward to something.",
    "Tell her about a search feature in an app you built or use.",
]
QUESTIONS = [
    "Ask who won a football match yesterday. Just the question, no asking to search.",
    "Ask what the weather is like today. Just the question.",
    "Ask how much something costs. Just the question.",
    "Ask what the capital of a country is. Just the question.",
    "Ask if she knows when a film comes out. Just the question.",
    "Ask her what is new in technology. Just the question.",
]
SEARCHES = [
    "tomorrow's weather, in a city you choose",
    "the age of an actor or singer you like (say the name)",
    "the price of a phone or computer you want",
    "the result of a match, with the names of the teams",
    "the newest version of a programming tool you use",
    "the date a film or a game comes out (say its name)",
    'anything, but stop for a second after "Search for", as if you are thinking',
    "news about a place or a person you choose",
]
SHORTS = [
    "the age of a famous person (say the name)",
    "tomorrow's weather in a city",
    "the price of one product",
    "the newest version of one programming tool",
    "the release date of one film or game (say its name)",
    "the last result of one team (say its name)",
]
ITEMS = [(f"short{i:02}", s) for i, s in enumerate(SHORTS, 1)]


PAGE = """<!doctype html><meta charset=utf-8><title>Phrase rule prototype</title>
<style>body{font:18px/1.5 system-ui;max-width:42rem;margin:3rem auto;padding:0 1rem}
h1{font-size:1rem;color:#666}#what{font-size:1.6rem;min-height:5rem}
button{font:inherit;padding:.6rem 1.4rem}#state{min-height:2rem;font-weight:bold}pre{white-space:pre-wrap;font-size:.85rem}</style>
<h1>PROTOTYPE: ways to ask Eimy for a lookup <span id=n></span></h1>
<p>Say <b>"Search for"</b> and then the subject, in one sentence. Example: "Search for the weather in Madrid."<br><b>One subject, under 5 seconds.</b> Choose real names. Do not read the text below out loud.</p>
<p id=what></p><button id=go>Start (space)</button> <button id=redo hidden>Record that one again</button>
<p id=state role=status></p><pre id=out></pre>
<script>
const items = ITEMS_JSON, $ = (id) => document.getElementById(id);
let at = items.findIndex((x) => !x.done), prev = -1, on = false, buf = [], ready;
if (at < 0) at = items.length;
function show() {
  const end = at >= items.length;
  $("n").textContent = end ? "" : `${at + 1} / ${items.length}`;
  $("what").textContent = end ? "All done. Go back to Claude." : "Search for\u2026 " + items[at].text;
  $("go").textContent = on ? "Stop (space)" : end ? "Show the score" : "Start (space)";
  $("redo").hidden = on || prev < 0;
}
async function mic() {
  const stream = await navigator.mediaDevices.getUserMedia({  // same settings as runtime.ts
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: false }, video: false });
  const ctx = new AudioContext({ sampleRate: 24000 });
  await ctx.audioWorklet.addModule("/audio-processor.js");
  const node = new AudioWorkletNode(ctx, "audio-processor");
  node.port.onmessage = (e) => on && buf.push(new Float32Array(e.data));
  ctx.createMediaStreamSource(stream).connect(node); node.connect(ctx.destination);
  await ctx.resume();
}
async function go() {
  if (at >= items.length) {
    $("state").textContent = "Scoring...";
    $("out").textContent = await (await fetch("/score")).text(); $("state").textContent = ""; return;
  }
  if (!on) {
    try { await (ready ??= mic()); } catch (e) { ready = null; $("state").textContent = "Microphone: " + e; return; }
    buf = []; on = true; $("state").textContent = "Recording. Speak now."; show(); return;
  }
  await new Promise((r) => setTimeout(r, 250)); on = false;
  const r = await fetch("/save/" + items[at].name, { method: "POST", body: new Blob(buf) });
  $("state").textContent = (r.ok ? "" : "NOT SAVED. ") + (await r.text());
  if (r.ok) { prev = at; do at++; while (items[at]?.done); }
  show();
}
let busy = false;
const press = async () => { document.activeElement?.blur(); if (!busy) { busy = true; try { await go(); } catch (e) { on = false; show(); $("state").textContent = "NOT SAVED. " + e; } finally { busy = false; } } };
$("go").onclick = press;
$("redo").onclick = () => { at = prev; prev = -1; show(); };
onkeydown = (e) => { if (e.code === "Space") { e.preventDefault(); if (!e.repeat) press(); } };
show();
</script>"""


def record() -> None:
    HERE.mkdir(exist_ok=True)
    names = [name for name, _ in ITEMS]
    worklet = Path(__file__).parents[2] / "frontend/public/worklets/audio-processor.js"

    worker = ThreadPoolExecutor(1)  # one at a time, so the timing is that of a call

    class Handler(BaseHTTPRequestHandler):
        def reply(self, body: bytes, kind: str = "text/plain", code: int = 200) -> None:
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path == "/audio-processor.js":
                self.reply(worklet.read_bytes(), "text/javascript")
            elif self.path == "/score":
                out = worker.submit(score).result()
                print(out, flush=True)
                self.reply(out.encode())
            elif self.path == "/":
                items = [
                    {"name": n, "text": t, "done": (HERE / f"{n}.wav").exists()} for n, t in ITEMS
                ]
                self.reply(PAGE.replace("ITEMS_JSON", json.dumps(items)).encode(), "text/html")
            else:
                self.reply(b"", code=404)

        def do_POST(self) -> None:
            name = self.path.removeprefix("/save/")
            data = self.rfile.read(int(self.headers["Content-Length"]))
            if name not in names:
                return self.reply(b"unknown", code=404)
            x = np.frombuffer(data, dtype="<f4")
            level = max((float(np.sqrt(np.mean(c * c))) for c in chunks(x)), default=0.0)
            print(f"{name}: {len(x) / SAMPLE_RATE:.1f} s, level {level:.3f}", flush=True)
            if level < 0.02:
                return self.reply(
                    f"Too quiet ({level:.3f}, needs 0.020). Again.".encode(), code=422
                )
            with wave.open(str(HERE / f"{name}.wav"), "wb") as w:
                w.setparams((1, 2, SAMPLE_RATE, 0, "NONE", ""))
                w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
            self.reply(f"Saved, {len(x) / SAMPLE_RATE:.1f} s, level {level:.3f}.".encode())

        def log_message(self, format: str, *args: object) -> None:
            print(time.strftime("%H:%M:%S"), format % args, flush=True)

    print("Open http://localhost:4180 and stop this with Ctrl+C when you are done.")
    ThreadingHTTPServer(("127.0.0.1", 4180), Handler).serve_forever()


def chunks(x: np.ndarray) -> list[np.ndarray]:
    return [x[i : i + 4096] for i in range(0, len(x), 4096)]  # the browser's chunk size


def hear(path: Path, quiet_s: float = 0.7) -> list[tuple[str, float]]:
    """(text, seconds from the end of speech to the text) for each utterance, as in a call."""
    with wave.open(str(path)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype("<f4") / 32767
    found: list[np.ndarray] = []
    transcript.QUIET_SAMPLES = int(quiet_s * SAMPLE_RATE)
    detector = UtteranceDetector(found.append)
    for c in chunks(np.concatenate([x, np.zeros(2 * SAMPLE_RATE, "<f4")])):
        detector.feed(c.tobytes())
    out = []
    for audio in found:
        t = time.perf_counter()
        text, _ = transcribe_cpu(audio)
        out.append((text, quiet_s + time.perf_counter() - t))
    return out


def score() -> str:
    cache = HERE / "heard2.json"
    heard = json.loads(cache.read_text()) if cache.exists() else {}
    transcribe_cpu(np.zeros(SAMPLE_RATE, "<f4"))  # load the model outside the timing
    lines: list[str] = []
    for quiet_s in (0.7, 1.5):
        lines.append(f"---- a sentence ends after {quiet_s} s of quiet")
        waits: list[float] = []
        caught = total = 0
        for name, _ in ITEMS:
            path = HERE / f"{name}.wav"
            if not path.exists():
                continue
            key = f"{name}:{path.stat().st_mtime_ns}:{quiet_s}"
            heard[key] = heard.get(key) or hear(path, quiet_s)
            queries = [q for text, _ in heard[key] if (q := fixed(text)) is not None]
            total += 1
            caught += bool(queries)
            waits += [s for _, s in heard[key]]
            lines.append(f"{name}  " + " | ".join(f"{t} ({s:.1f}s)" for t, s in heard[key]))
            lines.append(f"          query: {queries[0]!r}" if queries else "          NO LOOKUP")
        if waits:
            lines.append(f"phrase heard in {caught} of {total}")
            lines.append(
                f"text after {np.median(waits):.1f} s (median), {max(waits):.1f} s at most"
            )
    cache.write_text(json.dumps(heard))
    return "\n".join(lines)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "record"
    if mode == "text":
        lines = Path(sys.argv[2]).read_text(errors="replace").splitlines()
        hits = [(x, q) for x in lines if (q := rule(x)) is not None]
        for x, q in hits:
            print(f"{x}\n      query: {q!r}")
        print(f"{len(hits)} of {len(lines)} lines start a lookup")
    else:
        record() if mode == "record" else print(score())
