import { BaseFetchProvider } from "@/modules/utils";
import type { PayloadOfferConnection, ResponseOfferConnection } from "./interface";

class VoiceChatAvatarProvider extends BaseFetchProvider {
  
  async createOfferConnection(payload: PayloadOfferConnection) {
    return this._post<ResponseOfferConnection>("/offer", payload);
  }
}

const voiceChatAvatarProvider = new VoiceChatAvatarProvider();

export { voiceChatAvatarProvider };
