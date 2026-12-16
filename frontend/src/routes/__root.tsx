import { createRootRouteWithContext } from "@tanstack/react-router";
import type { RouterContext } from "@/router";
import { RootDocument } from "@/shared/root-document";
import "unfonts.css";
import "@/shared/styles/globals.css";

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
