# Pre-flight readiness

Scanned: PersonaPlex tickets #29 to #37. Checked 2026-12-14 on the owner's laptop.

## Credentials

None. Model files are public downloads.

## Tools

- [✓] `gh` authenticated
- [✓] `nvcc` 13.5, `cmake` 4.5.1, `ninja`, `g++` 16.2.1
- [✓] `uv` 0.13.12, `pnpm` 12.6.0, Node 26
- [✓] Playwright Chromium

## Environment

- [✓] RTX 3060 Laptop, 5777 of 6144 MiB free at check time
- [✓] 260 GB free disk
- [✓] Hugging Face model repo reachable

## Watch during the run

- One GPU: run only one model server at a time across cards.
- Plug the laptop in; tests reached 83 C.
- #37 needs the owner to speak to Emma.
