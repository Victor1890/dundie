import { BaseFetchProvider } from "@/modules/utils";
import type { PayloadNewSession, ResponseOfferConnection } from "./interface";

class SessionProvider extends BaseFetchProvider {
  async createNewSession(payload: PayloadNewSession) {
    return this._post<ResponseOfferConnection>("/new_session", payload);
  }
}

const sessionProvider = new SessionProvider();

export { sessionProvider };
