import { Link, useRouteContext } from "@tanstack/react-router";
import { AudioWaveform, Menu, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/modules/ui/components/button";
import { Route } from "@/routes/__root";
import { NAVBAR_LINKS } from "../constant";

export function LandingNav() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const ctx = useRouteContext({ from: Route.id });

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 50);
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header
      className={`sticky top-0 z-50 transition-all duration-300 ease-out ${
        scrolled
          ? "bg-background/90 backdrop-blur-md border-b border-hairline"
          : "bg-transparent"
      }`}
    >
      <nav className="layout-container flex items-center justify-between h-16 px-5 md:px-4">
        <Link to="/" className="flex items-center gap-2 font-medium shrink-0">
          <div
            className={`flex size-6 items-center justify-center rounded-md transition-colors duration-300 ${
              scrolled
                ? "bg-primary text-primary-foreground"
                : "bg-primary/10 text-primary"
            }`}
          >
            <AudioWaveform className="size-4" />
          </div>
          <span className="text-sm font-medium text-foreground">Dundie</span>
        </Link>

        <div className="hidden md:flex items-center gap-3">
          <Button
            asChild
            variant={!ctx.session.isLogged ? "default" : "ghost"}
            size="sm"
          >
            <Link to="/session">
              {ctx.session.isLogged ? "Dashboard" : "Start Speaking"}
            </Link>
          </Button>
        </div>

        <button
          type="button"
          className="md:hidden p-2 text-foreground"
          onClick={() => setOpen(!open)}
          aria-label={open ? "Close menu" : "Open menu"}
        >
          {open ? <X className="size-5" /> : <Menu className="size-5" />}
        </button>
      </nav>

      {open && (
        <div className="md:hidden border-t border-hairline bg-background/95 backdrop-blur-md px-5 py-4 space-y-3">
          {ctx.session.isLogged ? (
            <Link
              to="/session"
              className="block text-sm font-medium text-muted-foreground hover:text-foreground transition-colors py-1"
              onClick={() => setOpen(false)}
            >
              Dashboard
            </Link>
          ) : (
            <>
              <Link
                to="/auth/login"
                className="block text-sm font-medium text-muted-foreground hover:text-foreground transition-colors py-1"
                onClick={() => setOpen(false)}
              >
                Log in
              </Link>
              <Link
                to={NAVBAR_LINKS[0].href}
                className="block text-sm font-medium text-foreground hover:text-primary transition-colors py-1"
                onClick={() => setOpen(false)}
              >
                {NAVBAR_LINKS[0].label}
              </Link>
            </>
          )}
        </div>
      )}
    </header>
  );
}
