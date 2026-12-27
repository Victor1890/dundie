import { Tabs } from "radix-ui";
import { type CSSProperties, useEffect, useState } from "react";
import { TextButton } from "@/shared/components/common/text-button";
import { cn } from "@/shared/utils";

type Speaker = "You" | "Eimy";

interface Example {
	id: string;
	label: string;
	/** Who speaks first. The other one answers. */
	first: Speaker;
	line: string;
	/** The answer. `huge` is the word that matters. */
	small: string;
	huge: string;
	after: string;
	/** Eimy says `after` as a turn of her own. */
	eimyCloses?: boolean;
	/** Wide layout, in design pixels: the middle of the word the answer hangs from, and the size and top margin of `huge`. */
	x: number;
	size: number;
	top: number;
	/** Size of `huge` on a phone. */
	phoneSize: number;
}

const EXAMPLES: Example[] = [
	{
		id: "mistake",
		label: "Make a mistake",
		first: "You",
		line: "Yesterday I go to the market.",
		small: "Ah, you",
		huge: "went",
		after: "to the market! What did you buy?",
		x: 534,
		size: 270,
		top: -6,
		phoneSize: 124,
	},
	{
		id: "interrupt",
		label: "Interrupt her",
		first: "Eimy",
		line: "You let it sim",
		small: "Sorry, what is",
		huge: "simmer?",
		after: "To cook slowly, just below boiling.",
		eimyCloses: true,
		x: 444,
		size: 158,
		top: 12,
		phoneSize: 74,
	},
	{
		id: "forget",
		label: "Forget a word",
		first: "You",
		line: "What’s the thing… for rain?",
		small: "An",
		huge: "umbrella!",
		after: "Do you often forget yours?",
		x: 600,
		size: 134,
		top: 12,
		phoneSize: 68,
	},
];

const STEP_MS = 2200;
const INK = { You: "text-sage-deep", Eimy: "text-accent-deep" } as const;
const TURN = "transition-opacity duration-400 ease-out motion-reduce:transition-none";

/** A speaker's circle and name. In the wide layout, `top` is in design pixels and the circle hangs under the word. */
function Voice({ who, top, talking, first }: { who: Speaker; top: number; talking: boolean; first?: boolean }) {
	return (
		<div
			style={{ "--top": top } as CSSProperties}
			className={cn(
				"relative z-1 flex flex-col items-center self-start @2xl:absolute @2xl:top-[calc(var(--top)*var(--u))] @2xl:left-[calc(var(--x)*var(--u))] @2xl:-translate-x-1/2",
				INK[who],
			)}
		>
			<span
				aria-hidden="true"
				className={cn(
					"rounded-full transition-transform duration-600 ease-out motion-reduce:transform-none motion-reduce:transition-none",
					who === "You"
						? "size-7 bg-sage @2xl:size-[calc(44*var(--u))]"
						: "size-11 bg-accent @2xl:size-[calc(96*var(--u))]",
					talking && (who === "You" ? "scale-118" : "scale-112"),
				)}
			/>
			<span
				className={cn(
					"bg-cream pt-2 pb-1 text-ui leading-tight font-medium @2xl:absolute @2xl:bg-transparent @2xl:p-0",
					first ? "@2xl:top-1/2 @2xl:right-[calc(100%+1rem)] @2xl:-translate-y-1/2" : "@2xl:top-[calc(100%+.75rem)]",
				)}
			>
				{who}
			</span>
		</div>
	);
}

/** `step` is the turn being played: 1 to 3, or 0 to show them all. */
function Conversation({ example, step }: { example: Example; step: number }) {
	const { first, line, small, huge, after, eimyCloses, x, size, top, phoneSize } = example;
	const second = first === "You" ? "Eimy" : "You";
	const firstBottom = 122 + (first === "You" ? 44 : 96);
	const secondTop = first === "You" ? 234 : 290;
	const shown = (turn: number) => step === 0 || step >= turn;
	const closing = eimyCloses ? 3 : 2;

	return (
		<div
			// `--u` is one pixel of the design: 1200 wide, or 350 on a phone. The picture scales as a whole.
			className="relative grid grid-cols-[2.75rem_minmax(0,1fr)] gap-x-3 gap-y-4 tracking-heading [--u:min(100cqw/350,1.25px)] @2xl:block @2xl:h-[calc(520*var(--u))] @2xl:[--u:calc(100cqw/1200)]"
			style={
				{
					"--x": x,
					"--huge": size,
					"--huge-phone": phoneSize,
					"--huge-top": top,
					"--rule-top": firstBottom,
					"--rule-height": secondTop - firstBottom,
				} as CSSProperties
			}
		>
			<Voice who={first} top={122} talking={step === 1 || step === 3} first />
			<p
				className={cn(
					"m-0 text-[length:calc(54*var(--u))] leading-[1.05] @2xl:ml-[calc(-4*var(--u))] @2xl:whitespace-nowrap @2xl:text-[length:calc(97*var(--u))] @2xl:leading-[1.1] @2xl:tracking-[-0.045em]",
					INK[first],
				)}
			>
				{line}
			</p>

			<span
				aria-hidden="true"
				className={cn(
					"absolute col-start-1 row-span-1 row-start-1 top-3 -bottom-4 left-[1.375rem] w-px bg-ink @2xl:top-[calc(var(--rule-top)*var(--u))] @2xl:bottom-auto @2xl:left-[calc(var(--x)*var(--u))] @2xl:h-[calc(var(--rule-height)*var(--u))]",
					TURN,
					!shown(2) && "opacity-0",
				)}
			/>

			<div className={cn("flex justify-center @2xl:contents", TURN, !shown(2) && "opacity-0")}>
				<Voice who={second} top={secondTop} talking={step === 2} />
			</div>
			<p
				className={cn(
					"m-0 text-2xl leading-tight @2xl:absolute @2xl:top-[calc(166*var(--u))] @2xl:left-[calc((var(--x)+70)*var(--u))] @2xl:whitespace-nowrap @2xl:text-[length:calc(32*var(--u))] @2xl:tracking-[-0.025em]",
					TURN,
					INK[second],
					!shown(2) && "opacity-0",
				)}
			>
				{small}{" "}
				<span className="mt-1 mb-3 ml-[-0.03em] block text-[length:calc(var(--huge-phone)*var(--u))] leading-[.86] tracking-[-0.06em] @2xl:mt-[calc(var(--huge-top)*var(--u))] @2xl:mb-[calc(28*var(--u))] @2xl:text-[length:calc(var(--huge)*var(--u))]">
					{huge}
				</span>{" "}
				<span className={cn("block", TURN, eimyCloses && INK.Eimy, !shown(closing) && "opacity-0")}>
					{eimyCloses && <span className="sr-only">Eimy: </span>}
					{after}
				</span>
			</p>
		</div>
	);
}

/** What a call with Eimy sounds like, in three short examples. */
export function ExampleConversation({ className }: { className?: string }) {
	const [id, setId] = useState(EXAMPLES[0].id);
	const [step, setStep] = useState(0);
	const last = EXAMPLES.find((example) => example.id === id)?.eimyCloses ? 3 : 2;

	useEffect(() => {
		if (step === 0) return;
		const timer = setTimeout(() => setStep(step < last ? step + 1 : 0), STEP_MS);
		return () => clearTimeout(timer);
	}, [step, last]);

	return (
		<Tabs.Root
			value={id}
			onValueChange={(next) => {
				setId(next);
				setStep(0);
			}}
			className={className}
		>
			<div className="mb-3 flex flex-wrap items-center gap-x-6.5 @2xl:mb-4.5">
				<h2 id="example-title" className="m-0 text-ui font-medium">
					Example conversation
				</h2>
				<Tabs.List
					aria-labelledby="example-title"
					className="flex flex-wrap gap-x-5 @max-2xl:order-1 @max-2xl:basis-full @2xl:gap-x-6.5"
				>
					{EXAMPLES.map((example) => (
						<Tabs.Trigger key={example.id} value={example.id} asChild>
							<TextButton className="text-muted decoration-transparent hover:text-ink aria-selected:text-ink aria-selected:decoration-current">
								{example.label}
							</TextButton>
						</Tabs.Trigger>
					))}
				</Tabs.List>
				<TextButton className="ml-auto" onClick={() => setStep(step ? 0 : 1)}>
					{step ? "Stop" : "Play example"}
				</TextButton>
			</div>
			{EXAMPLES.map((example) => (
				<Tabs.Content
					key={example.id}
					value={example.id}
					className="focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ink"
				>
					<Conversation example={example} step={step} />
				</Tabs.Content>
			))}
		</Tabs.Root>
	);
}
