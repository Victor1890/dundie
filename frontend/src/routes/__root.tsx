import { createRootRouteWithContext } from "@tanstack/react-router";
import { RootDocument } from "@/modules/core/root-document";
import type { RouterContext } from "@/router";
import "unfonts.css";
import "@/modules/ui/styles/globals.css";

export const Route = createRootRouteWithContext<RouterContext>()({
  head: () => ({
    meta: [
      {
        charSet: "utf-8",
      },
      {
        name: "viewport",
        content: "width=device-width, initial-scale=1",
      },
      {
        title: "Dundie - Your AI Teacher for Learning English",
      },
    ],
  }),
  shellComponent: RootDocument,
});
