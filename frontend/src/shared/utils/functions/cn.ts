import { type ClassValue, clsx } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

/** Our type sizes. Without this list, tailwind-merge reads `text-ui` as a color and drops `text-ink`. */
const twMerge = extendTailwindMerge({
	extend: {
		theme: {
			text: [
				"small",
				"ui",
				"lead",
				"card-title",
				"heading",
				"headline",
				"subheading",
				"giant",
				"display",
				"page-title",
				"cta",
				"accordion",
				"quote",
				"reply",
				"reply-sm",
			],
		},
	},
});

export function cn(...inputs: ClassValue[]) {
	return twMerge(clsx(inputs));
}
