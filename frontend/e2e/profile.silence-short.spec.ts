import { backend } from "./support/control";
import { expect, test } from "./support/test";

test("silence-short profile runs the backend with a 6 s limit", async () => {
	expect(await backend.status()).toMatchObject({ running: true, time_limit: 900, silence_limit: 6 });
});
