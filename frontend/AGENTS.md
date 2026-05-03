# AGENTS.md - AI Coding Instructions

You are an expert AI software engineer assigned to this Next.js project. You must strictly follow these rules, boundaries, and architectural patterns.

---

## 🚦 CRITICAL DIRECTIVES

1. **NEVER** run `pnpm run build` during an interactive session. It overrides development caches and crashes hot-reloading. Always use the dev server.
2. **DO NOT** delete files or execute arbitrary `git` commands (like push/rebase) unless explicitly requested.
3. **THINK BEFORE CODING**: Use detailed chain-of-thought planning before outputting large blocks of code.
4. **Package manager is `pnpm`** — never use `npm` or `yarn` to install or run scripts.

---

## 🛠️ TECH STACK & ECOSYSTEM

| Tool | Version | Notes |
|---|---|---|
| Next.js | `16.2.3` | App Router |
| React | `19.2.4` | |
| TypeScript | `^5` | `strict: true` |
| Tailwind CSS | `^4` | No `tailwind.config.js` — uses `@import "tailwindcss"` |
| Zustand | `5.0.12` | Client UI/call state |
| TanStack Query | `5.99.0` | Async server-state cache |
| Biome | `2.2.0` | Replaces ESLint **and** Prettier — do not add either |
| radix-ui | `^1.4.3` | Primitive components |
| shadcn/ui | new-york style | Aliases point to `@/modules/ui/` (see below) |

### State Management Hierarchy

Use the **lowest-level tool** that satisfies the requirement:

1. **React Server Component** — server data that never changes on the client
2. **TanStack Query** (`useQuery` / `useMutation`) — async data that needs caching, refetching, or optimistic updates
3. **Zustand** (`use*Store`) — shared synchronous UI state across multiple client components (call status, modal open, etc.)
4. **`useState`** — state truly local to a single component

### Tailwind CSS v4 Caveats

- Import: `@import "tailwindcss"` (no config file — Tailwind v4 is zero-config)
- All color tokens use **`oklch()`**, not `hsl`. Match this when adding new tokens.
- Dark mode uses a class-based custom variant: `@custom-variant dark (&:is(.dark *))`
- `tw-animate-css` is available for animation utilities

---

## 🏗️ PROJECT STRUCTURE

```text
src/
├── app/                        # Next.js App Router shell (thin)
│   ├── layout.tsx              # Root layout — fonts + RootProviders + MainLayout
│   ├── page.tsx                # Entry page — delegates to a module page component
│   └── root-providers.tsx      # 'use client' — QueryClientProvider (QueryClient at MODULE level)
├── modules/
│   ├── ui/                     # Design system
│   │   ├── components/
│   │   │   ├── ui/             # shadcn primitives (Button, etc.)
│   │   │   ├── common/         # Shared layout pieces (Header, etc.)
│   │   │   └── layout/         # Layout wrappers (DefaultLayout, MainLayout)
│   │   ├── styles/
│   │   │   └── globals.css     # Tailwind v4 entry + CSS tokens
│   │   └── utils/
│   │       └── functions/cn.ts # cn() = twMerge(clsx(...))
│   ├── utils/                  # Base infrastructure
│   │   ├── functions/
│   │   │   └── fetch.ts        # BaseFetchProvider class (base for all API services)
│   │   └── constants/
│   │       └── error-message.ts # ERROR_CODE_MESSAGES map — strings are in SPANISH
│   └── {feature}/              # Feature module (e.g. voice-avatar)
│       ├── constant.ts         # Module-level constants
│       ├── types.ts            # Shared types/interfaces for this module
│       ├── components/         # 'use client' UI components
│       ├── hooks/              # 'use client' browser/Web API hooks
│       ├── pages/              # Orchestrator page component (wires stores + hooks + components)
│       ├── services/           # API class extending BaseFetchProvider
│       ├── store/              # Zustand stores (use*Store)
│       └── utils/              # Module-scoped utilities
└── types/
    └── global.d.ts             # Window augmentation (SpeechRecognition, etc.)
```

### shadcn Aliases

The `components.json` remaps shadcn defaults. Use these paths — **not** the shadcn defaults:

| Purpose | Alias |
|---|---|
| `cn()` utility | `@/modules/ui/utils` |
| shadcn primitives | `@/modules/ui/components/ui/` |
| Shared layout | `@/modules/ui/components/common/` or `layout/` |

---

## 🎨 CODING CONVENTIONS

### 1. Server vs. Client Components

- Default to **Server Components**. Only add `'use client'` when the component uses event listeners, browser APIs, or React hooks (`useState`, `useEffect`, etc.).
- **Anti-pattern**: Do not use `useEffect` to fetch data on mount. Fetch directly in the Server Component.
- All feature components under `modules/{feature}/components/` are client components — they consume Zustand stores and browser hooks.

### 2. Data Fetching & Mutations

- Fetch in Server Components with `async/await`. Parallelize independent fetches with `Promise.all()`.
- Client-side API calls go through a **service class** that extends `BaseFetchProvider` (`@/modules/utils`).
- **Mutations**: Use **Server Actions** for data mutations that touch a database. Co-locate or put them in `app/actions/`.
- For external REST API calls from the client (e.g., voice chat backend), use the service class pattern directly — not Server Actions.

### 3. Security

- **ALWAYS** authenticate and authorize inside Server Actions.
- Use `zod` to validate all input payloads in Server Actions and Route Handlers.
- The backend URL is read from `process.env.NEXT_PUBLIC_API_URL` (defaults to `http://localhost:8000`). Never hardcode it elsewhere.

### 4. TypeScript & Syntax

- `strict: true` is enforced. All code must type-check with `pnpm dlx tsc --noEmit`.
- Use `interface` for object shapes; `type` for unions and primitives.
- Use explicit return types on exported functions, hooks, and utilities.
- `moduleResolution: "bundler"` — use the `@/*` alias (maps to `src/`) in all imports.

### 5. Formatting & Linting (Biome)

- **Biome** handles both linting and formatting. There is no ESLint or Prettier config.
- `indentStyle: "space"`, `indentWidth: 2`
- Import order is enforced automatically by Biome's `assist.organizeImports`.
- Run `pnpm run lint` to check; `pnpm run format` to auto-fix formatting.

### 6. Error Messages

- Error code → message mappings live in `src/modules/utils/constants/error-message.ts`.
- All user-facing error strings are in **Spanish**. Preserve this when adding new entries.

---

## 📋 COMMAND REFERENCE

```bash
pnpm run dev          # Start dev server (always use this — never build)
pnpm run lint         # Biome lint check
pnpm run format       # Biome auto-format (writes files)
pnpm dlx tsc --noEmit # TypeScript type check
```

---

## 🧩 PATTERNS & EXAMPLES

### Zustand Store

```ts
// src/modules/{feature}/store/myFeature.store.ts
import { create } from 'zustand';

interface MyFeatureState {
  count: number;
  increment: () => void;
}

export const useMyFeatureStore = create<MyFeatureState>((set) => ({
  count: 0,
  increment: () => set((state) => ({ count: state.count + 1 })),
}));
```

- No middleware unless necessary.
- Export as `use*Store` — consumed directly in `'use client'` components.
- **Do not** instantiate `QueryClient` inside a component — it lives at module level in `root-providers.tsx`.

### API Service Class

```ts
// src/modules/{feature}/services/api.ts
import { BaseFetchProvider } from '@/modules/utils';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

class MyFeatureProvider extends BaseFetchProvider {
  constructor() {
    super(API_BASE_URL);
  }

  async getData(id: string): Promise<MyData> {
    return this.get<MyData>(`/data/${id}`);
  }
}

export const myFeatureApi = new MyFeatureProvider();
```

### Server Component Data Fetching

```tsx
// Preferred: fetch at the server component level
import { myFeatureApi } from '@/modules/my-feature/services/api';

export default async function Page() {
  const data = await myFeatureApi.getData('123');
  return <div>{data.title}</div>;
}
```

### ❌ Anti-pattern: useEffect for data fetching

```tsx
'use client'
export default function Page() {
  const [data, setData] = useState(null);
  // WRONG: fetch in Server Component instead
  useEffect(() => { fetch('/api/data').then(r => r.json()).then(setData) }, []);
  return <div>{data?.title}</div>;
}
```

### Creating a New Feature Module

Follow the `voice-avatar` module as the canonical reference:

```text
src/modules/{feature}/
├── constant.ts       # e.g. export const FEATURE_NAME = "..."
├── types.ts          # Shared interfaces
├── components/       # 'use client' presentational components
├── hooks/            # 'use client' hooks wrapping browser APIs
├── pages/index.tsx   # Orchestrator — 'use client', wires stores + hooks + components
├── services/api.ts   # Extends BaseFetchProvider
├── store/            # One file per Zustand store, named use*Store
└── utils/            # Pure functions scoped to this module
```

Register the page component in `src/app/page.tsx` (or a new route) as a thin delegate.
