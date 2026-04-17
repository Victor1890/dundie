import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { MainLayout } from "@/modules/ui/components/layout/main";
import "@/modules/ui/styles/globals.css";
import { cn } from "@/modules/ui/utils";
import { RootProviders } from "./root-providers";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "DEMO - Voice Avatar",
  description:
    "A demo showcasing a voice avatar interface with song information and controls.",
  generator: "Victor Rosario",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={cn(
        "h-full antialiased",
        geistSans.variable,
        geistMono.variable,
      )}
      suppressHydrationWarning
    >
      <body className="h-screen flex flex-col overflow-hidden">
        <RootProviders>
          <MainLayout>{children}</MainLayout>
        </RootProviders>
      </body>
    </html>
  );
}
