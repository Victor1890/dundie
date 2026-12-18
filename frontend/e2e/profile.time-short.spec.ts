import { backend } from "./support/control";
import { expect, test } from "./support/test";

test("time-short profile runs the backend with an 8 s limit", async () => {
	expect(await backend.status()).toMatchObject({ running: true, time_limit: 8, silence_limit: 180 });
});
