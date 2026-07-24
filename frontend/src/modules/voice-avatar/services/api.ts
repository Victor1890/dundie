import { BaseFetchProvider } from "@/modules/utils";
import type { SessionResponse } from "./interface";

class SessionProvider extends BaseFetchProvider {
	async createSession() {
		return this._post<SessionResponse>("/sessions", {});
	}
}

const sessionProvider = new SessionProvider();

export { sessionProvider };
