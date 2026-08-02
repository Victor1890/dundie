import { MessageSquareText, Mic, Sparkles } from "lucide-react";

export const STATS = [
	{ value: "10K+", label: "Conversations held" },
	{ value: "4.9", label: "Average rating" },
	{ value: "95%", label: "User satisfaction" },
	{ value: "24/7", label: "Always available" },
] as const;

export const FEATURES = [
	{
		icon: MessageSquareText,
		title: "Voice-First Conversations",
		description:
			"Speak naturally with Emma, an AI teacher that listens, responds, and adapts to your level in real time.",
	},
	{
		icon: Mic,
		title: "Real-Time Transcription",
		description:
			"Every word you say is transcribed instantly. Review your conversations, catch mistakes, and track improvement.",
	},
	{
		icon: Sparkles,
		title: "Live Grammar Feedback",
		description: "Get gentle corrections as you speak. Fix mistakes in the moment, before they become habits.",
	},
] as const;

export const STEPS = [
	{
		number: "01",
		title: "Sign up in seconds",
		description: "Create your account and start speaking immediately. No setup, no configuration.",
	},
	{
		number: "02",
		title: "Have a real conversation",
		description: "Talk with Emma about anything — your day, your work, or topics you want to practice.",
	},
	{
		number: "03",
		title: "Track your progress",
		description: "Review transcripts, see your improvements, and build confidence over time.",
	},
] as const;

export const TESTIMONIALS = [
	{
		quote:
			"I've tried every language app out there. Dundie is the first one that actually felt like a real conversation. My confidence has skyrocketed.",
		name: "Maria Santos",
		role: "Product Designer",
		initials: "MS",
	},
	{
		quote:
			"The real-time feedback is a game changer. I used to be afraid of speaking English at work — now I look forward to it.",
		name: "Kenji Watanabe",
		role: "Software Engineer",
		initials: "KW",
	},
	{
		quote:
			"Finally, an app that doesn't feel like homework. I practice every morning with my coffee and it's become the best part of my day.",
		name: "Amira Hassan",
		role: "Marketing Manager",
		initials: "AH",
	},
] as const;

export const FAQS = [
	{
		question: "How is Dundie different from other language apps?",
		answer:
			"Most apps rely on multiple choice and text-based exercises. Dundie uses real voice conversations with an AI teacher, giving you the closest experience to speaking with a real person — available 24/7.",
	},
	{
		question: "Do I need any special equipment?",
		answer:
			"Just a device with a microphone — your phone, laptop, or tablet works perfectly. No headsets or external mics required.",
	},
	{
		question: "What levels is Dundie designed for?",
		answer:
			"Dundie works best for intermediate learners (B1-C1) who already have basic vocabulary but want to improve fluency and confidence. Advanced speakers use it to polish their accent and nuance.",
	},
	{
		question: "Is my conversation data private?",
		answer:
			"Yes. Your conversations are encrypted and never shared. Transcripts are stored only in your account and you can delete them at any time.",
	},
	{
		question: "Can I try Dundie for free?",
		answer: "Yes — sign up and start speaking right away. No credit card required to begin your first conversation.",
	},
] as const;

export const PRODUCT_LINKS = [
	{ label: "Features", href: "#features" },
	{ label: "How It Works", href: "#how-it-works" },
	{ label: "FAQ", href: "#faq" },
];

export const LEGAL_LINKS = [
	{ label: "Privacy Policy", href: "#" },
	{ label: "Terms of Service", href: "#" },
];

export const NAVBAR_LINKS = [{ label: "Start Speaking", href: "/session" }];
