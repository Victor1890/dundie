import { test as base } from "@playwright/test";
import { backend } from "./control";
import type { ProfileName } from "./profiles";

/**
 * `profile` is a per-project option. The auto worker fixture is the project's
 * beforeAll: it switches the backend once, before the project's first test.
 */
export const test = base.extend<object, { profile: ProfileName; useProfile: undefined }>({
	profile: ["default", { option: true, scope: "worker" }],
	useProfile: [
		async ({ profile }, use) => {
			await backend.use(profile);
			await use(undefined);
		},
		{ auto: true, scope: "worker" },
	],
});

export { expect } from "@playwright/test";
