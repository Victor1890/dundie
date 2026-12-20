import { errorText, OVERLOADED_TEXT } from "../libs/call-errors";
import { endedText, warningText } from "../libs/call-limits";
import { useCallStore } from "../store/call.store";
import type { TextMessage } from "./types";

interface MessageContext {
	/** True once `session_ready` arrived; decides which error text to show. */
	wasLive: () => boolean;
	/** Hang up and show `notice` on the start screen. */
	endCall: (notice: string) => void;
}

/** Applies one server message to the call store. No React, so it is tested directly. */
export function applyMessage(message: TextMessage, ctx: MessageContext, store = useCallStore.getState()) {
	switch (message.type) {
		case "full_transcription":
			store.setSpeaking(false);
			store.setThinking(true);
			store.setLatency(message.latency_ms);
			store.addTurn("you", message.text);
			break;
		case "assistant_text":
			store.appendLive(message.text);
			break;
		case "speaking":
			store.setSpeaking(message.speaking);
			break;
		case "full_response":
			store.clearLive();
			store.addTurn("eimy", message.text);
			store.setLatency(message.latency_ms);
			break;
		case "grammar_insight":
			store.addInsight({ original: message.original, corrected: message.corrected, suggestions: message.suggestions });
			break;
		case "overloaded":
			store.flashOverload(OVERLOADED_TEXT);
			break;
		case "call_warning":
			store.setWarning(warningText(message.reason, message.seconds_left));
			break;
		case "call_warning_cleared":
			store.setWarning(null);
			break;
		case "call_ended":
			ctx.endCall(endedText(message.reason));
			break;
		case "error":
			ctx.endCall(errorText(message.message, ctx.wasLive()));
			break;
		case "session_ready":
			break;
	}
}
