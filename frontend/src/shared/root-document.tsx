import { HeadContent, Scripts } from "@tanstack/react-router";

export function RootDocument({ children }: { children: React.ReactNode }) {
	return (
		<html lang="en-US" suppressHydrationWarning>
			<head>
				<HeadContent />
			</head>
			<body className="text-ink" suppressHydrationWarning>
				{/* Paper grain, drawn on the spheres by id */}
				<svg width="0" height="0" className="absolute" aria-hidden="true">
					<defs>
						<filter id="grain" x="0" y="0" width="100%" height="100%">
							<feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" stitchTiles="stitch" />
							<feColorMatrix type="saturate" values="0" />
						</filter>
					</defs>
				</svg>
				{children}
				<Scripts />
			</body>
		</html>
	);
}
