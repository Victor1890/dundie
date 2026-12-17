# QA v1 issue #66 (head 573e517)
- AC1 grep `api/sessions|SessionResponse` in frontend/src: 0 hits
- AC2 socket URL = `${appConfig.wsUrl}/transcriptions` (useWebSocketStream.ts:91), no query
- AC3 `setSessionId(data.session_id)` only in `session_ready` branch (useWebSocketStream.ts:137-138); socket effect deps `[isCallActive]`
- AC4 pnpm check 0 errors (15 existing warnings), pnpm test 15/15, pnpm build ok
Test gaps (not written, Medium): no unit test for useWebSocketStream session_ready handling.
