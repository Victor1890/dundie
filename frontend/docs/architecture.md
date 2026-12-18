# Architecture

Code is grouped by domain, not by file type.
It works for any app that has one place where the parts are wired together: a web app with a router, a desktop app, a terminal app.
Some parts are optional. Each optional part says when to use it, and a project that does not need it ignores its section and its rules.
The [worked example](#worked-example-this-repo) shows it in this repo.

## Layers

| Layer | Holds | May import |
| --- | --- | --- |
| Composition layer | The app's entry points and the wiring between modules | modules (public entries), `shared/`, and `content/` if it exists |
| `src/modules/<domain>/` | Everything one domain owns | itself, `shared/`, and `content/` if it exists |
| `src/shared/` | App shell, cross-cutting concerns, and code that no domain owns | `shared/`, and `content/` if it exists |
| `src/content/` (optional) | Static pages: authored text and site-wide settings | nothing |

```mermaid
graph TD
  composition["composition layer"] -->|public entries| A["module A"]
  composition -->|public entries| B["module B"]
  composition --> shared
  composition -.-> content
  A --> shared
  A -.-> content
  B --> shared
  B -.-> content
  shared -.-> content
```

Dashed arrows go to `content/`, which is optional.
There is no arrow between module A and module B.

## Composition layer

This is the one place that knows several modules.
In a web app it is the routing layer. In a terminal app it is the commands.

| App | Composition layer |
| --- | --- |
| Next.js (App Router) | `app/` or `src/app/` |
| TanStack Router / Start | `src/routes/` |
| Nuxt 4 | `app/pages/` |
| React Router (framework mode) | `app/routes.ts` and the route modules it names |
| Terminal app | `src/cli/` (one file per command) |
| Desktop app | the folders that create the windows and screens |

- A file in this layer calls modules and combines them. Thin files (a route, a command) are the norm.
- A **wiring file** is allowed when combining modules takes runtime code that a thin file cannot hold: callbacks, subscriptions, a provider that creates something once for the whole app. It still only connects modules. It holds no business rules.
- Logic that can be tested without the entry point belongs in a module.
- Keep `modules/` and `shared/` outside the composition folders.

## Modules

- One module per domain, named with the project's own domain word.
- A module name must differ from every file and folder name used anywhere under `src/` (`components`, `libs`), from the composition folder names, and from `server`.
- Create a folder only when there is a file for it.

```text
src/modules/<domain>/
  index.ts      public entry, safe for the UI side
  server.ts     public entry, privileged side only (optional)
  pages/        whole screens that a route renders
  components/
  hooks/
  stores/       state of this domain, one file per concern (optional)
  libs/         logic without UI
  constants/    data that only this domain uses
  engine/       only for long-lived processes (optional)
```

- Inside a module, use relative imports.
- Export only what the composition layer uses.
- Everything not exported is free to change.

### Public entries

| Entry | Export | When |
| --- | --- | --- |
| `index.ts` | Anything the UI side can run | Always |
| `server.ts` | Code that must not run in the UI: secrets, file system, database, server data loading, a desktop app's main process | Only when the module has such code |

- "Safe for the UI side" means that nothing reachable from `index.ts` imports privileged code or APIs that exist only on the privileged side.
- Make a UI import of `server.ts` fail the build, with whatever marker the framework or bundler offers.
- An app without a UI/privileged split, such as a terminal app, uses only `index.ts`.

## `shared/`

- Code starts in its module.
- Move it to `shared/` when a second domain needs it **and it knows no domain**.
- The app shell (layout, navigation, theme) is in `shared/` from the start.
- `shared/` never imports a module.
- Data that one domain uses goes in that module's `constants/`.
- If two modules need the same domain code, do not put it in `shared/`. Either the two are really one domain, so merge them, or the composition layer passes the value from one to the other.

### Cross-cutting concerns

Some concerns are needed by every domain and have no screens or commands of their own: theme, who is signed in (session), translations, feature flags, analytics, error reporting, logging, the API client. Name them early and keep them in `shared/`, so nobody turns one of them into a module that every other module must import.

A concern that grows its own screens and rules (sign-in, billing) is a module. The composition layer then gives it to the others through a provider, a slot or a function.

## `content/` (optional)

Use it when the app has static pages: a portfolio, documents, or info pages inside any app.

- `content/` holds authored text (for example MDX entries) and site-wide settings, not logic.
- It imports nothing. The types it needs live in `content/types.ts`, so `shared/` and modules can import `content/` without a cycle.
- An app without static pages has no `content/`, and every rule that mentions it is skipped.

## Communication between modules

Modules never import each other.
When one screen or command needs two domains, the composition layer combines them.
The receiving module always declares the shape it needs. It never imports the type from the other module.

### Pass data

```tsx
// composition: a route
import { getWritingStats } from "@/modules/editorial/server";
import { StatsPage } from "@/modules/stats";

export default function Route() {
  return <StatsPage writing={getWritingStats()} />;
}

// modules/stats/pages/StatsPage.tsx
export default function StatsPage(props: {
  writing: { posts: number; words: number; minutes: number };
}) {
  /* ... */
}
```

The type checker verifies in the composition layer that both shapes match.

### Pass UI

The receiving module leaves a slot. The composition layer fills it.

```tsx
// composition: a route
import { LatestPosts } from "@/modules/editorial";
import { HomePage } from "@/modules/profile";

export default function Route() {
  return <HomePage latestPosts={<LatestPosts /* props */ />} />;
}

// modules/profile/pages/HomePage.tsx
export default function HomePage({ latestPosts }: { latestPosts: React.ReactNode }) {
  return <main>{latestPosts}</main>;
}
```

The app shell in `shared/` can leave slots too (a header, a side panel). The root layout fills them with module parts.

### Pass behavior

When one module must act on, or react to, another, the receiving module declares a function and the composition layer passes it in.

```tsx
// composition: a wiring file next to the route
"use client";
import { NoteList } from "@/modules/notes";
import { RemindButton } from "@/modules/reminders";

export default function NotesCompose({ notes }: { notes: { id: string; text: string }[] }) {
  return <NoteList notes={notes} renderAction={(note) => <RemindButton noteId={note.id} />} />;
}
```

```ts
// composition: a terminal command
import { addNote } from "@/modules/notes";
import { scheduleReminder } from "@/modules/reminders";

export function add(text: string, when?: string) {
  const note = addNote(text);
  if (when) scheduleReminder({ noteId: note.id, when });
}
```

- A server-rendered route cannot pass functions to client components, so the first case needs a wiring file. A command can call both modules directly.
- Events work the same way: a module declares `onChange`, another exports the function that reacts, and the composition layer connects them. All connections stay in one visible place, and lint can see them. There is no global event bus.

## State (optional)

Use it when the app has global state: state that several parts of the app read or change, and that outlives one screen or one command. An app without it skips this section.

How state is held is a project choice. The rules below do not depend on it.

- Every piece of state has one owner: a module (its own domain), or `shared/` (cross-cutting state such as theme, session, locale, flags).
- A module's state lives inside the module. Its public entry exports what the composition layer needs: how to read it, how to change it, and how to create it.
- Another module never reads it. The composition layer connects the two: it passes values (data) or functions (behavior), as in [Communication between modules](#communication-between-modules).
- `shared/` holds only cross-cutting state. It never combines module state: a combined store in `shared/` that imports the modules' parts would break rule 5.
- State that must live as long as the app (an engine's store) is created once by the composition layer and handed down.

The same rules fit every way of holding state:

| Shape | How it works | What the module exports | Who assembles it |
| --- | --- | --- | --- |
| Independent stores | Each module has its own store | A way to create it, and its readers and writers | Nobody combines them. The composition layer creates them and connects them through arguments |
| One combined store | One store for the whole app | Its own part: how to change it and how to read it | The composition layer assembles the parts into the store |
| Provided through the UI | State handed down the UI tree | The provider and its readers | The composition layer mounts the providers |

### Example: independent stores

The example uses Zustand. Any other store follows the same layout. A module can have several stores, one per concern, each in its own file:

```text
src/modules/notes/
  index.ts          public entry: exports only what the composition layer needs
  stores/
    index.ts        internal barrel for the module's own files
    list.ts         app-wide data, created by the composition layer
    form.ts         state of the form (private to the module)
    modal.ts        state of the modal (private to the module)
```

A flat layout (`form.store.ts`, `modal.store.ts`) works the same way. Keep one convention across the project.

```ts
// modules/notes/stores/form.ts
import { create } from "zustand";

type FormState = {
  draft: string;
  actions: {
    setDraft: (draft: string) => void;
    reset: () => void;
  };
};

const useFormStore = create<FormState>()((set) => ({
  draft: "",
  actions: {
    setDraft: (draft) => set({ draft }),
    reset: () => set({ draft: "" }),
  },
}));

// Components read one value or the actions, never the whole store.
export const useDraft = () => useFormStore((state) => state.draft);
export const useFormActions = () => useFormStore((state) => state.actions);
```

```ts
// modules/notes/stores/modal.ts
import { create } from "zustand";

type ModalState = {
  isOpen: boolean;
  actions: {
    open: () => void;
    close: () => void;
  };
};

const useModalStore = create<ModalState>()((set) => ({
  isOpen: false,
  actions: {
    open: () => set({ isOpen: true }),
    close: () => set({ isOpen: false }),
  },
}));

export const useIsModalOpen = () => useModalStore((state) => state.isOpen);
export const useModalActions = () => useModalStore((state) => state.actions);
```

```ts
// modules/notes/stores/list.ts
import { createStore } from "zustand/vanilla";

type Note = { id: string; text: string };

type ListState = {
  notes: readonly Note[];
  has: (id: string) => boolean;
  add: (text: string) => void;
};

// A factory: the composition layer decides when the store is created.
export const createNotesStore = () =>
  createStore<ListState>()((set, get) => ({
    notes: [],
    has: (id) => get().notes.some((note) => note.id === id),
    add: (text) =>
      set((state) => ({
        notes: [...state.notes, { id: String(state.notes.length + 1), text }],
      })),
  }));
```

```ts
// modules/notes/stores/index.ts
export { createNotesStore } from "./list.ts";
export { useDraft, useFormActions } from "./form.ts";
export { useIsModalOpen, useModalActions } from "./modal.ts";
```

```ts
// modules/notes/index.ts
// Public entry: only what the composition layer needs.
// The form and modal stores stay private to the module's own components.
export { createNotesStore } from "./stores/index.ts";
```

The module's own components import `stores/` through relative paths. Other code only sees what `index.ts` exports.

```ts
// modules/reminders/stores/reminders.ts
import { createStore } from "zustand/vanilla";

// The shape this module needs from outside. It does not import the notes module.
type NotesLookup = { has: (noteId: string) => boolean };

type RemindersState = {
  items: readonly { noteId: string; when: string }[];
  schedule: (noteId: string, when: string) => void;
};

export const createRemindersStore = (notes: NotesLookup) =>
  createStore<RemindersState>()((set) => ({
    items: [],
    schedule: (noteId, when) => {
      if (!notes.has(noteId)) throw new Error("Unknown note");
      set((state) => ({ items: [...state.items, { noteId, when }] }));
    },
  }));
```

```ts
// composition layer: creates each shared store once and connects them
import { createNotesStore } from "../modules/notes/index.ts";
import { createRemindersStore } from "../modules/reminders/index.ts";

export const notes = createNotesStore();
export const reminders = createRemindersStore({
  has: (id) => notes.getState().has(id), // the composition layer connects them
});
```

Good practices shown above:

- One store per concern (`form`, `modal`, `list`), not one store for the whole module.
- A store file does not export the store itself. It exports selector hooks (`useDraft`) and one `actions` group, so a component subscribes to one value and does not re-render for unrelated changes.
- The public entry exports only what other layers need. The form and modal stores stay private.
- A store that another part of the app must reach (`list`) is a factory. The composition layer creates it once and hands it down. A store that only the module's own components use (`form`, `modal`) stays inside the module.
- A module that needs something from another module declares the shape it needs (`NotesLookup`) and receives it as an argument.

### For any shape

- **One combined store:** each module types its readers against its own part, never against the whole store. The type of the whole comes from the composition layer, which a module may not import (rule 4), or from other modules (rule 1). The key under which a module's part is mounted is part of its contract: write it in the module's public entry.
- **Apps that render on a server:** state that depends on a request or a user is created per request or per instance, never as a module-level variable. One server handles many requests, so a global would leak state between users. State that starts from a fixed value and changes only through client events (an open modal, a draft) can stay module-level.
- **A cache of server data** is not global client state. Its keys and fetchers belong to the module that owns the data. When an action in one module must refresh another module's data, the composition layer connects them: the first module declares a callback such as `onSaved`, and the second exports the function that refreshes.
- **Engines:** an engine's store only needs a way to subscribe and a way to read a snapshot. Any store with those two qualifies.

## Server and client (optional)

Use it for frameworks that split the UI into parts rendered on a server and interactive parts that run in the client.

- Pages and static parts render on the server.
- Only interactive files are marked as client files.
- Providers are collected in one client file that the root layout renders.
- Code that needs privileged access goes in the module's `server.ts`. The route imports it.

## Engine (optional)

Use it when logic outlives a single call or render and keeps running by itself: a connection, a player, a file watcher, a background job, an interactive loop.

Why: components re-render and unmount, events arrive faster than a UI should render, and logic inside a component needs a real runtime to test. An engine is plain code that owns the live process. The UI, or the command, only reads it.

```text
src/modules/<domain>/
  engine/
    session.ts      state machine for the live process
    store.ts        external store the UI subscribes to
    runtime.ts      the only file that touches the real runtime (sockets, files, devices)
    types.ts        state, messages and ports
```

- Engine code goes in the module's `engine/`: plain TypeScript, no UI framework imports.
- The engine never calls a runtime API directly. It receives ports as arguments (a socket, a file store, a clock).
- `runtime.ts` builds the real ports. Test it in the real runtime. Test everything else with fakes.
- The UI reads the engine through an external store with immutable snapshots, using whatever the UI framework offers for subscribing to external state. Where the UI is also rendered on a server, the server render reads the same snapshot. See [State](#state-optional).
- Use one status type (`idle`, `connecting`, `running`), not several booleans.
- Every slow async step checks an `epoch` counter when it finishes. Each start and stop bumps the counter, so a late result from a cancelled call is discarded.
- High-frequency values (levels, positions, progress ticks) stay out of the store. Give them their own subscription and let the UI write them to a ref, a canvas or a CSS variable.

**A hot data path stays in one module.**

- Data that flows many times per second (frames, chunks, pointer events, output streams) never crosses a module boundary.
- Props, slots and callbacks are for data that changes per page, per command or per click.
- If two parts must talk on every tick, they are one module. Split by what changes together, not by runtime API.
- When bytes must reach another module, give it an address instead (a URL, a file path). The consumer fetches the bytes itself.
- Lint cannot enforce this. Record it in an ADR and check it in review.

## Tests

Test what is expensive to break. Do not test everything.

**Test it** when it has branches, state, timing or async work, or when its failure hurts users: an engine, a store with rules, a complex component (a chat, a form with validation), and the flows people depend on (log in, sign out, complete a form, pay).

**Skip it** when the code is trivial and a mistake shows at once: a `slugify` function in `libs/`, a formatter, constants, a component that only lays out its props, wiring with no logic.

Where a test lives depends on how many parts of the app it touches:

| What the test covers | Where it lives | Examples |
| --- | --- | --- |
| Logic inside one module | Next to the code, `*.test.ts` | A store with rules, an engine, a parser with edge cases |
| A complex component or screen of one module | Next to the component, inside the module | A chat, a form with validation |
| Modules connected by the composition layer | Next to the wiring file, in the composition layer | A callback from one module that refreshes another |
| A flow that crosses modules, run as a user would run it | `e2e/` at the project root, outside `src/`. One file per flow | `login`, `sign-out`, `complete-form`, `checkout` |

Why a flow that crosses modules does not live in a module: a module never imports another module, and a test that logs in, then opens another domain's page, needs both. The composition layer may import modules, but a flow test is not a piece of wiring. The `e2e/` folder drives the running app from the outside (a browser, a command, a request). It imports nothing from `src/`, so the import rules do not apply to it.

A flow that stays inside one module (a form whose fields, validation and submit all belong to it) is tested in that module.

How to write them:

- Pass outside dependencies in as arguments (`fetch`, a content source, the ports of an engine), so a test needs no mocks of modules.
- Without alias support in the test runner, files a test imports at runtime use relative imports.
- Test an engine without the real runtime. Cover the races: a stop that arrives before an async step finishes, a late result from a cancelled call, an event from a replaced connection.
- Keep flow tests few. Cover the paths whose failure stops the product, and test the details lower down.

## Enforce with a linter

Rules that only live in a document break.
The boundaries are the same whatever linter the project uses.
This section states them once, then shows them in ESLint and in Biome.
Use the one the project already runs. Do not run both for the same rule.
Run it in CI, together with the type check, the tests and the build.

### The rules

| # | Files | Must not import | Message |
| --- | --- | --- | --- |
| 1 | `src/modules/<a>/` | another module (`@/modules/<b>`, `../<b>`) | A module never imports another module. Combine them in the composition layer. |
| 2 | `src/modules/<a>/` | itself through the alias (`@/modules/<a>`) | Inside a module, use relative imports. |
| 3 | `src/modules/<a>/` | its own `server.ts` (`../server`) | A module never imports its own server entry. |
| 4 | `src/modules/`, `src/shared/`, `src/content/` | the composition layer | Only the composition layer imports the composition layer. |
| 5 | `src/shared/`, `src/content/` | any module | shared and content never import a module. |
| 6 | `src/content/` | `shared/` | content imports nothing: its types live in content/. |
| 7 | the composition layer | a module's files other than `index` and `server` | Import a module through its public entry. |

Both setups below share these requirements:

- `@/` points to `src/`, and the composition folders are under `src/`. Widen the patterns if they are not.
- The one project setting is the list of composition folders (`app`, `routes`, `cli`).
- Every module is named in the config. ESLint reads the names from `src/modules/`; Biome has them written in `biome.json`.
- Rules 5 and 6 cost nothing when `content/` does not exist.
- Each group of files gets **one** block or override that holds all of its patterns. In ESLint, a later block that sets the same rule for the same files replaces the earlier one's options instead of merging them, so a second block (for example one that bans `lodash`) can switch the boundaries off without any error. Keep the same discipline in Biome overrides, and add any other restricted import to the existing patterns instead of a new block.
- The patterns match only `@/...` and relative paths. Imports of packages pass, even when their path ends like a folder name (`some-package/app`).
- No file or folder under `src/` may share a name with a module, a composition folder, or `server`, because both linters match import paths as text. `./libs/stats` inside `editorial` would look like the `stats` module.
- If the framework auto-imports code without an `import` line, keep module code out of the auto-imported folders, because there is nothing to check.

### ESLint

Uses the core rule [`no-restricted-imports`](https://eslint.org/docs/latest/rules/no-restricted-imports) with `regex` patterns, in a flat config.
The config is JavaScript, so it reads the module names from `src/modules/` each time it runs.

```js
// eslint.config.mjs
import { readdirSync } from "node:fs";

// The only line that changes between projects: the folders of the composition layer under src/.
// A Next.js app: "app". A TanStack app: "routes". A terminal app: "cli".
const ROUTING = ["app"];

const modules = readdirSync("src/modules", { withFileTypes: true })
  .filter((entry) => entry.isDirectory())
  .map((entry) => entry.name);

// One block per group of files: a later block that sets the same rule replaces it.
const restrict = (files, patterns, ignores = []) => ({
  files: [files],
  ignores,
  rules: { "no-restricted-imports": ["error", { patterns }] },
});

const noComposition = {
  regex: `^(@/|(\\.\\./)+)(${ROUTING.join("|")})(/|$)`,
  message: "Only the composition layer imports the composition layer.",
};
const noModules = {
  regex: "^(@/|(\\.\\./)+)modules(/|$)",
  message: "shared and content never import a module.",
};
const noShared = {
  regex: "^(@/|(\\.\\./)+)shared(/|$)",
  message: "content imports nothing: its types live in content/.",
};

export default [
  // Add your framework's config and TypeScript parser here.
  ...modules.map((name) => {
    const others = modules.filter((other) => other !== name).join("|");
    return restrict(`src/modules/${name}/**`, [
      { regex: `^@/modules/${name}(/|$)`, message: "Inside a module, use relative imports." },
      { regex: "^\\.{1,2}/(.*/)?server(\\.ts)?$", message: "A module never imports its own server entry." },
      noComposition,
      ...(others
        ? [{
            regex: `^(@/modules/|(\\.\\./)+(modules/)?)(${others})(/|$)`,
            message: "A module never imports another module. Combine them in the composition layer.",
          }]
        : []),
    ]);
  }),
  restrict("src/shared/**", [noModules, noComposition]),
  restrict("src/content/**", [noModules, noComposition, noShared]),
  restrict(
    "src/**",
    [{
      regex: "^(@/|\\.{1,2}/(.*/)?)modules/[^/]+/(?!server$)",
      message: "Import a module through its public entry (index or server).",
    }],
    ["src/{modules,shared,content}/**"],
  ),
];
```

- Checks static `import`, `import type`, and `export … from`.
- Does **not** check `import()` or `require()`.

### Biome

Uses [`noRestrictedImports`](https://biomejs.dev/linter/rules/no-restricted-imports/) (group `style`, off by default, so set its level). Requires Biome 2.2 or later for `patterns`.
The rules are written in `biome.json` as one `overrides` entry per group of files.
`patterns` take gitignore-style globs that match the import path as written, and a leading `!` makes an exception.

The example has three modules: `editorial`, `profile`, `stats`, and the composition folder `app`.

```json
{
  "$schema": "./node_modules/@biomejs/biome/configuration_schema.json",
  "overrides": [
    {
      "includes": ["src/modules/editorial/**"],
      "linter": { "rules": { "style": { "noRestrictedImports": { "level": "error", "options": { "patterns": [
        { "group": ["@/modules/editorial", "@/modules/editorial/**"], "message": "Inside a module, use relative imports." },
        { "group": ["./server", "../server", "../**/server"], "message": "A module never imports its own server entry." },
        { "group": ["@/app", "@/app/**", "../app", "../app/**", "../**/app", "../**/app/**"], "message": "Only the composition layer imports the composition layer." },
        { "group": ["@/modules/profile", "@/modules/profile/**", "../profile", "../profile/**", "../**/profile", "../**/profile/**", "@/modules/stats", "@/modules/stats/**", "../stats", "../stats/**", "../**/stats", "../**/stats/**"], "message": "A module never imports another module. Combine them in the composition layer." }
      ] } } } } }
    },
    {
      "includes": ["src/modules/profile/**"],
      "linter": { "rules": { "style": { "noRestrictedImports": { "level": "error", "options": { "patterns": [
        { "group": ["@/modules/profile", "@/modules/profile/**"], "message": "Inside a module, use relative imports." },
        { "group": ["./server", "../server", "../**/server"], "message": "A module never imports its own server entry." },
        { "group": ["@/app", "@/app/**", "../app", "../app/**", "../**/app", "../**/app/**"], "message": "Only the composition layer imports the composition layer." },
        { "group": ["@/modules/editorial", "@/modules/editorial/**", "../editorial", "../editorial/**", "../**/editorial", "../**/editorial/**", "@/modules/stats", "@/modules/stats/**", "../stats", "../stats/**", "../**/stats", "../**/stats/**"], "message": "A module never imports another module. Combine them in the composition layer." }
      ] } } } } }
    },
    {
      "includes": ["src/modules/stats/**"],
      "linter": { "rules": { "style": { "noRestrictedImports": { "level": "error", "options": { "patterns": [
        { "group": ["@/modules/stats", "@/modules/stats/**"], "message": "Inside a module, use relative imports." },
        { "group": ["./server", "../server", "../**/server"], "message": "A module never imports its own server entry." },
        { "group": ["@/app", "@/app/**", "../app", "../app/**", "../**/app", "../**/app/**"], "message": "Only the composition layer imports the composition layer." },
        { "group": ["@/modules/editorial", "@/modules/editorial/**", "../editorial", "../editorial/**", "../**/editorial", "../**/editorial/**", "@/modules/profile", "@/modules/profile/**", "../profile", "../profile/**", "../**/profile", "../**/profile/**"], "message": "A module never imports another module. Combine them in the composition layer." }
      ] } } } } }
    },
    {
      "includes": ["src/shared/**"],
      "linter": { "rules": { "style": { "noRestrictedImports": { "level": "error", "options": { "patterns": [
        { "group": ["@/modules", "@/modules/**", "../modules", "../modules/**", "../**/modules", "../**/modules/**"], "message": "shared and content never import a module." },
        { "group": ["@/app", "@/app/**", "../app", "../app/**", "../**/app", "../**/app/**"], "message": "Only the composition layer imports the composition layer." }
      ] } } } } }
    },
    {
      "includes": ["src/content/**"],
      "linter": { "rules": { "style": { "noRestrictedImports": { "level": "error", "options": { "patterns": [
        { "group": ["@/modules", "@/modules/**", "../modules", "../modules/**", "../**/modules", "../**/modules/**"], "message": "shared and content never import a module." },
        { "group": ["@/app", "@/app/**", "../app", "../app/**", "../**/app", "../**/app/**"], "message": "Only the composition layer imports the composition layer." },
        { "group": ["@/shared", "@/shared/**", "../shared", "../shared/**", "../**/shared", "../**/shared/**"], "message": "content imports nothing: its types live in content/." }
      ] } } } } }
    },
    {
      "includes": ["src/**", "!src/modules/**", "!src/shared/**", "!src/content/**"],
      "linter": { "rules": { "style": { "noRestrictedImports": { "level": "error", "options": { "patterns": [
        { "group": ["@/modules/*/**", "../**/modules/*/**", "./modules/*/**", "!@/modules/*/server", "!../**/modules/*/server", "!./modules/*/server"], "message": "Import a module through its public entry (index or server)." }
      ] } } } } }
    }
  ]
}
```

- For another composition folder, replace the six `app` patterns in each entry with the same six for that folder, for example `cli`.
- Without `content/`, nothing changes: the overrides for a missing folder match no files.
- Each module has its own entry. It lists every other module in its last pattern.
- **Adding a module** means two edits: a new entry for it, and its name in the last pattern of every existing module entry.
- Checks static `import`, `import type`, `export … from`, `import()`, and `require()`.
- Run it with `biome lint` or `biome ci`.

### Comparison

| | ESLint | Biome |
| --- | --- | --- |
| Pattern syntax | Regular expressions | Gitignore-style globs |
| Adding a module | Automatic (reads `src/modules/`) | Edit `biome.json` by hand |
| `import()` and `require()` | Not checked | Checked |
| Speed on a large repo | Slower | Faster |

## New project checklist

1. Choose the composition folders, and decide which optional parts apply: `content/`, `server.ts`, state, engines.
2. Write down the domains and their names.
3. Create `src/modules/<domain>/index.ts` for each one.
4. Create `src/shared/`. Create `src/content/` only if the app has static pages.
5. Set the `@/` alias to `src/`.
6. Add the linter config (ESLint or Biome) and run it in CI with the type check, tests and build. Add `e2e/` when the app has flows worth protecting.
7. Add one deliberate cross-module import, confirm the linter fails, then remove it.
8. Record the rule as a decision, for example [ADR 0001](adr/0001-routes-compose-independent-modules.md).

## Worked example: this repo

Next.js App Router, so the composition layer is `src/app/`. It uses `content/` and `server.ts`, and no engine.

| Module | `index.ts` | `server.ts` |
| --- | --- | --- |
| `editorial` | `LatestPosts`, `EntryListPage` | entry queries, detail route, feed, sitemap, writing stats |
| `profile` | `AboutPage`, `HomePage` | none |
| `stats` | `StatsPage` | GitHub summary and contribution activity |
| `utilities` | `UtilitiesPage` | none |

| Route | Composition |
| --- | --- |
| `/` | `editorial` latest posts go into the `profile` home page as UI |
| `/stats` | `editorial` writing numbers go into the `stats` page as data |
| `/about` | `content/` page text and the `profile` about page |

- Domain words come from [`GLOSSARY.md`](../GLOSSARY.md).
- `shared/` holds the app shell, theme context, metadata, date and scroll helpers.
- Linter config: [`eslint.config.mjs`](../eslint.config.mjs), with a fixed list of module names.

## Known gaps

- `profile` and `stats` import some of their own files through `@/modules/...` instead of relative paths. Rule 2 reports these.
- `content/` imports types from `shared/` (`meta.ts`, `socialMedia.ts`). Rule 6 reports these; move the types to `content/types.ts`.
- The ESLint config uses a fixed list of module names. Switch to the folder-based version above.
- No CI runs the linter, the type check, the tests or the build.
- With ESLint, `import()` is not checked. Biome checks it.
- With Biome, a new module has no boundary rules until its entry is added to `biome.json`. Step 7 of the checklist catches this.
- The hot-path rule cannot be linted.
