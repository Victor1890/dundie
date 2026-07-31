import { Link } from "@tanstack/react-router";
import { AudioWaveform } from "lucide-react";
import { ACCOUNT_LINKS, LEGAL_LINKS, PRODUCT_LINKS } from "../constant";

export function LandingFooter() {
  return (
    <footer className="sticky bottom-0 -z-10 flex w-full min-w-0 flex-col isolate bg-foreground text-background">
      <div className="relative z-10 flex min-h-0 flex-1 flex-col box-border py-12 sm:py-20">
        <div className="layout-container flex min-h-0 min-w-0 flex-1 flex-col px-5 md:px-4">
          <div className="flex min-h-0 flex-1 flex-col">
            {/* Logo — low opacity */}
            <Link
              to="/"
              aria-label="Dundie home"
              className="pointer-events-auto self-start no-underline flex items-center opacity-20 h-9 md:h-11 mb-12 sm:mb-16"
            >
              <div className="flex size-6 items-center justify-center rounded-md bg-background/20 text-background">
                <AudioWaveform className="size-4" />
              </div>
              <span className="ml-2 text-sm font-medium text-background">
                Dundie
              </span>
            </Link>

            {/* Nav grid */}
            <div className="mt-auto flex w-full flex-col gap-8 sm:gap-12">
              <nav
                aria-label="Footer"
                className="grid grid-cols-1 gap-y-3 whitespace-nowrap text-sm sm:text-base font-light text-background md:grid-cols-[max-content_max-content_max-content] md:gap-x-42.5 md:gap-y-0"
              >
                <div className="flex flex-col items-start gap-y-2.5">
                  {PRODUCT_LINKS.map((link) => (
                    <a
                      key={link.label}
                      href={link.href}
                      className="opacity-50 hover:opacity-70 transition-opacity"
                    >
                      {link.label}
                    </a>
                  ))}
                </div>
                <div className="flex flex-col items-start gap-y-2.5">
                  {ACCOUNT_LINKS.map((link) => (
                    <Link
                      key={link.label}
                      to={link.href}
                      className="opacity-50 hover:opacity-70 transition-opacity"
                    >
                      {link.label}
                    </Link>
                  ))}
                </div>
                <div className="flex flex-col items-start gap-y-2.5 mt-6 md:mt-0">
                  {LEGAL_LINKS.map((link) => (
                    <a
                      key={link.label}
                      href={link.href}
                      className="opacity-50 hover:opacity-70 transition-opacity"
                    >
                      {link.label}
                    </a>
                  ))}
                </div>
              </nav>

              {/* Copyright */}
              <div className="flex flex-col items-start gap-2 pt-1 text-xs text-background/30 font-light">
                <p>© {new Date().getFullYear()} Dundie. All rights reserved.</p>
                <p>Alpha</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </footer>
  );
}
