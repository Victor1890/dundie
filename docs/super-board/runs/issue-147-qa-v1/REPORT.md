# QA v1 · issue 147 · PR 148

Command: `cd backend && uv run pytest tests/test_setup_duplex.py tests/test_run_duplex.py -v` -> 25 passed (`pytest.log`).

| AC | Test | Result |
|---|---|---|
| 18 `.pt` files after setup | `test_darwin_extracts_voices` (asserts 18) | pass |
| sha256 mismatch deletes + non-zero | `test_darwin_voices_checksum_mismatch_deletes_and_fails` | pass |
| unsafe entry, nothing extracted | `test_darwin_unsafe_archive_entry_extracts_nothing` x3 (`/abs.pt`, `../up.pt`, `voices/../../up.pt`) | pass |
| run-duplex missing voice hint | `test_darwin_missing_voice_names_setup_command`, `test_darwin_checks_the_configured_voice` | pass |

`ruff check`: 2 E402 in `tests/test_relay.py`, present on main, not in this diff.

Test gaps (not written, Medium/Low): symlink entries in the archive are not rejected by name check; no test for a truncated/unreadable archive path (`/unreadable` branch).
