import { BaseFetchProvider } from "@/modules/utils";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface ChatResponse {
    text: string;
    audio: Blob;
}

class VoiceChatAvatarProvider extends BaseFetchProvider {

    constructor() {
        super(API_BASE_URL)
    }

    async sendMessage(
        prompt: string,
        options?: {
            speaker?: number;
            temperature?: number;
            topk?: number;
            signal?: AbortSignal;
        },
    ): Promise<ChatResponse> {
        const response = await fetch(`${API_BASE_URL}/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                text: prompt,
                speaker: options?.speaker ?? 0,
                temperature: options?.temperature ?? 0.9,
                topk: options?.topk ?? 50,
            }),
            signal: options?.signal,
        });

        if (!response.ok) {
            const detail = await response.text().catch(() => response.statusText);
            throw new Error(`Chat API error (${response.status}): ${detail}`);
        }

        const text = response.headers.get("X-Response-Text") ?? "";
        const audio = await response.blob();

        return { text, audio };
    }

    reset() {
        return this._delete<boolean>("/chat/reset");
    }

}

const voiceChatAvatarProvider = new VoiceChatAvatarProvider();

export { voiceChatAvatarProvider };