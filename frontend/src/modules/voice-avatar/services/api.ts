import { BaseFetchProvider } from "@/modules/utils";
import { PayloadOfferConnection, ResponseOfferConnection } from "./interface";

export interface ChatResponse {
  text: string;
  audio: Blob;
}

class VoiceChatAvatarProvider extends BaseFetchProvider {
  constructor() {
    super();
  }

  async createOfferConnection(payload: PayloadOfferConnection) {
    return this._post<ResponseOfferConnection>("/offer", payload);
  }
}

const voiceChatAvatarProvider = new VoiceChatAvatarProvider();

export { voiceChatAvatarProvider };
