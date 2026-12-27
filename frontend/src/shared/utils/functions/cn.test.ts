import { expect, it } from "vitest";
import { cn } from "./cn";

it("keeps a color next to one of our type sizes, and lets a later size win", () => {
	expect(cn("text-ink text-ui")).toBe("text-ink text-ui");
	expect(cn("text-ui", "text-lead")).toBe("text-lead");
});
