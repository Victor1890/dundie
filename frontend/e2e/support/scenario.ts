import type { Scenario } from "./fake-model-server";
import { CONTROL_URL } from "./profiles";

/** Reset the fake model server to its normal scenario. */
export async function resetFake() {
	const res = await fetch(`${CONTROL_URL}/reset`, { method: "POST" });
	if (!res.ok) throw new Error(`fake /reset: ${res.status}`);
}

/** Switch the fake model server to `scenario` (resets its stats first). */
export async function setScenario(scenario: Scenario) {
	const res = await fetch(`${CONTROL_URL}/scenario`, { method: "POST", body: JSON.stringify(scenario) });
	if (!res.ok) throw new Error(`fake /scenario: ${res.status} ${await res.text()}`);
}
