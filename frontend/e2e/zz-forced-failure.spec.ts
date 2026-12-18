import { expect, test } from "@playwright/test";

test("forced failure for issue 96 QA", () => {
	expect(1).toBe(2);
});
