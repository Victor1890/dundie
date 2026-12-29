import { afterEach, describe, expect, it, vi } from "vitest";

async function wsUrl(vars: Record<string, string>) {
	vi.resetModules();
	vi.stubGlobal("window", { location: { href: "https://dundie.test/session" } });
	vi.stubEnv("DD_BACKEND_URL", "");
	vi.stubEnv("DD_WS_BASE_URL", "");
	for (const [name, value] of Object.entries(vars)) vi.stubEnv(name, value);
	return (await import("./config")).appConfig.wsUrl;
}

afterEach(() => {
	vi.unstubAllEnvs();
	vi.unstubAllGlobals();
});

describe("appConfig.wsUrl", () => {
	it("comes from the backend URL, or from the override", async () => {
		expect(await wsUrl({})).toBe("ws://localhost:4000/ws");
		expect(await wsUrl({ DD_BACKEND_URL: "https://api.test/" })).toBe("wss://api.test/ws");
		expect(await wsUrl({ DD_WS_BASE_URL: "ws://h:1/x/" })).toBe("ws://h:1/x");
	});

	it("is the page's own address for a backend URL of /", async () => {
		expect(await wsUrl({ DD_BACKEND_URL: "/" })).toBe("wss://dundie.test/ws");
	});
});
