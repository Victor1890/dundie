import { CONTROL_URL, type Limits, PROFILES, type ProfileName } from "./profiles";

export type BackendStatus = (Limits & { running: true; pid: number; restarted?: boolean }) | { running: false };

async function call(method: "GET" | "POST", path: string, body?: object): Promise<BackendStatus> {
	const res = await fetch(`${CONTROL_URL}${path}`, { method, body: body && JSON.stringify(body) });
	if (!res.ok) throw new Error(`control ${method} ${path}: ${res.status} ${await res.text()}`);
	return (await res.json()) as BackendStatus;
}

export const backend = {
	status: () => call("GET", "/backend"),
	/** Run the backend with this profile. Restarts it only when limits differ or it is down. */
	use: (profile: ProfileName) => call("POST", "/backend", PROFILES[profile]),
	/** Kill the backend and leave it down (drop journeys). */
	kill: () => call("POST", "/backend/kill"),
};
