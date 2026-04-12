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

    sendMessage(
        prompt: string,
        options?: {
            speaker?: number;
            temperature?: number;
            topk?: number;
            signal?: AbortSignal;
        },
    ) {
        return this._post<ChatResponse, {
            text: string;
            speaker: number;
            temperature: number;
            topk: number;
        }>(
            "/chat",
            {
                text: prompt,
                speaker: options?.speaker ?? 0,
                temperature: options?.temperature ?? 0.9,
                topk: options?.topk ?? 50,
            }
        )
    }

    reset() {
        return this._delete<boolean>("/chat/reset");
    }

}

const voiceChatAvatarProvider = new VoiceChatAvatarProvider();

export { voiceChatAvatarProvider };