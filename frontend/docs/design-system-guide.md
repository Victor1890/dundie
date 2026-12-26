# Design System Guide: Voice Chat Application

A comprehensive guide for styling the Dundie browser client (TanStack Start) using Tailwind CSS v4 and shadcn/ui with standard semantic tokens.

---

## Table of Contents

1. [Color System Architecture](#color-system-architecture)
2. [Token Reference](#token-reference)
3. [Using Tokens in Components](#using-tokens-in-components)
4. [Dark Mode Implementation](#dark-mode-implementation)
5. [Layout Patterns](#layout-patterns)
6. [Component Styling Best Practices](#component-styling-best-practices)
7. [Common Patterns](#common-patterns)

---

## Color System Architecture

### How It Works

The design uses **standard shadcn/Tailwind semantic tokens** - no custom variables needed.

```
:root (raw values)  -->  @theme inline (mappings)  -->  Tailwind classes
--background        -->  --color-background        -->  bg-background
--primary           -->  --color-primary           -->  bg-primary
```

### Token Philosophy

| Purpose | Token | Class |
|---------|-------|-------|
| Base layer | `--background` | `bg-background` |
| Raised surfaces | `--card` | `bg-card` |
| Interactive/hover | `--muted` or `--secondary` | `bg-muted`, `bg-secondary` |
| Secondary text | `--muted-foreground` | `text-muted-foreground` |
| Primary text | `--foreground` | `text-foreground` |
| Brand/accent | `--primary` | `bg-primary`, `text-primary` |
| Destructive | `--destructive` | `bg-destructive` |

---

## Token Reference

### Background Colors

| Token | Light Mode | Dark Mode | Usage |
|-------|------------|-----------|-------|
| `background` | `oklch(0.12 0 0)` | `oklch(0.08 0 0)` | Main page background |
| `card` | `oklch(0.18 0 0)` | `oklch(0.12 0 0)` | Cards, elevated surfaces |
| `muted` | `oklch(0.24 0 0)` | `oklch(0.18 0 0)` | Hover states, subtle backgrounds |
| `secondary` | `oklch(0.24 0 0)` | `oklch(0.18 0 0)` | Secondary buttons, highlights |
| `accent` | `oklch(0.24 0 0)` | `oklch(0.18 0 0)` | Accent backgrounds |

### Text Colors

| Token | Light Mode | Dark Mode | Usage |
|-------|------------|-----------|-------|
| `foreground` | `oklch(0.98 0 0)` | `oklch(0.95 0 0)` | Primary text |
| `muted-foreground` | `oklch(0.65 0 0)` | `oklch(0.55 0 0)` | Secondary/subdued text |
| `card-foreground` | `oklch(0.98 0 0)` | `oklch(0.95 0 0)` | Text on cards |

### Brand Colors

| Token | Value | Usage |
|-------|-------|-------|
| `primary` | `oklch(0.65 0.2 145)` | Green accent, CTAs, avatars |
| `primary-foreground` | Dark background | Text on primary |
| `destructive` | `oklch(0.55 0.2 25)` | Error states, end call |

### Border & Input

| Token | Usage |
|-------|-------|
| `border` | Default borders |
| `input` | Form input backgrounds |
| `ring` | Focus rings (matches primary) |

---

## Using Tokens in Components

### Method 1: Utility Classes (Recommended)

```tsx
// Backgrounds
<div className="bg-background" />      // Main background
<div className="bg-card" />            // Elevated surface
<div className="bg-muted" />           // Subtle/hover background
<div className="bg-primary" />         // Brand color

// Text
<p className="text-foreground" />        // Primary text
<p className="text-muted-foreground" /> // Secondary text
<p className="text-primary" />          // Brand colored text

// Borders
<div className="border border-border" />
<input className="bg-input border-border" />
```

### Method 2: With Opacity

```tsx
<div className="bg-primary/80" />           // 80% opacity
<div className="bg-muted/50" />             // 50% opacity
<span className="text-foreground/70" />    // 70% opacity text
```

### Method 3: Arbitrary Values (Avoid Unless Necessary)

```tsx
// Only for one-off cases not covered by tokens
<div className="bg-[oklch(0.15_0_0)]" />
```

---

## Dark Mode Implementation

### Current Setup

The design system defaults to a dark Spotify-inspired theme. Both `:root` and `.dark` use dark colors, with `.dark` being slightly deeper.

### Enabling Dark Mode

```tsx
// layout.tsx - Already dark by default
<html>
  <body>{children}</body>
</html>

// For even darker variant
<html className="dark">
  <body>{children}</body>
</html>
```

### Conditional Styling (If Needed)

```tsx
// Only if you need light/dark variants
<div className="bg-card dark:bg-background" />
```

---

## Layout Patterns

### Flexbox (Primary - Use for Most Layouts)

```tsx
// Horizontal centering
<div className="flex items-center justify-center">

// Space between items
<div className="flex items-center justify-between gap-4">

// Vertical stack
<div className="flex flex-col gap-4">

// Responsive direction
<div className="flex flex-col lg:flex-row gap-6">
```

### Layout Container

```tsx
<main className="layout-container">
  {/* Responsive padding: 1rem -> 1.5rem -> 2rem */}
</main>
```

### Full-Height Layouts

```tsx
// Full viewport height
<main className="min-h-screen bg-background">

// Split panel layout
<div className="h-screen flex flex-col lg:flex-row">
  <div className="flex-1">{/* Panel 1 */}</div>
  <div className="flex-1">{/* Panel 2 */}</div>
</div>
```

---

## Component Styling Best Practices

### 1. Use Semantic Token Names

```tsx
// GOOD - Semantic meaning
<div className="bg-card" />
<span className="text-muted-foreground" />

// BAD - Direct color values
<div className="bg-[#1a1a1a]" />
<span className="text-gray-400" />
```

### 2. Consistent Spacing Scale

```tsx
// GOOD - Tailwind scale
<div className="p-4 gap-6 mb-8" />

// BAD - Arbitrary values
<div className="p-[17px] gap-[23px] mb-[31px]" />
```

### 3. Interactive States

```tsx
// Button with states
<button className="
  bg-primary 
  hover:bg-primary/90 
  active:bg-primary/80 
  transition-colors
">

// Card with hover
<div className="
  bg-card 
  hover:bg-muted 
  transition-colors 
  cursor-pointer
">
```

### 4. Focus States (Accessibility)

```tsx
<button className="
  focus:outline-none 
  focus:ring-2 
  focus:ring-ring 
  focus:ring-offset-2 
  focus:ring-offset-background
">
```

### 5. Typography Hierarchy

```tsx
// Heading
<h1 className="text-2xl md:text-3xl font-semibold text-foreground">

// Body text
<p className="text-base text-muted-foreground leading-relaxed">

// Caption/metadata
<span className="text-sm text-muted-foreground/70">
```

---

## Common Patterns

### Elevated Card

```tsx
<div className="bg-card rounded-xl p-6 border border-border">
  <h3 className="text-lg font-semibold text-foreground mb-2">
    Card Title
  </h3>
  <p className="text-muted-foreground">
    Card content goes here.
  </p>
</div>
```

### Primary Button (Pill)

```tsx
<button className="
  px-6 py-3 
  bg-primary text-primary-foreground 
  rounded-full 
  font-semibold 
  hover:bg-primary/90 
  transition-colors
">
  Action
</button>
```

### Ghost Button

```tsx
<button className="
  px-4 py-2 
  bg-transparent text-foreground 
  rounded-lg 
  hover:bg-muted 
  transition-colors
">
  Secondary
</button>
```

### Avatar Circle

```tsx
<div className="
  w-12 h-12 
  rounded-full 
  bg-primary 
  flex items-center justify-center
">
  <span className="text-primary-foreground font-medium">M</span>
</div>
```

### Live Indicator

```tsx
<div className="flex items-center gap-2">
  <span className="w-2 h-2 rounded-full bg-primary animate-pulse" />
  <span className="text-sm font-medium text-primary">Live</span>
</div>
```

### Chat Message - User

```tsx
<div className="bg-primary text-primary-foreground rounded-2xl rounded-br-md px-4 py-3">
  {message}
</div>
```

### Chat Message - Caller

```tsx
<div className="bg-card text-card-foreground rounded-2xl rounded-bl-md px-4 py-3">
  {message}
</div>
```

### Destructive Button

```tsx
<button className="
  px-4 py-2 
  bg-destructive text-destructive-foreground 
  rounded-lg 
  hover:bg-destructive/90 
  transition-colors
">
  End Call
</button>
```

### Scrollable Container

```tsx
<div className="overflow-y-auto scrollbar-hide">
  {/* Content */}
</div>
```

---

## Quick Reference

### Background Classes

```
bg-background        --> Main dark background
bg-card              --> Elevated surfaces (cards, panels)
bg-muted             --> Subtle backgrounds, hover states
bg-secondary         --> Secondary interactive elements
bg-primary           --> Brand green
bg-destructive       --> Error/danger red
```

### Text Classes

```
text-foreground        --> Primary text (white)
text-muted-foreground  --> Secondary text (gray)
text-primary           --> Brand green text
text-destructive       --> Error text
```

### Border Classes

```
border-border    --> Default border color
border-input     --> Input field borders
ring-ring        --> Focus ring color
```

### Shadcn/UI Integration

All shadcn components automatically use these tokens:

```tsx
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"

// Default styling works out of the box
<Button>Default</Button>
<Card>Content</Card>

// Custom variants still available
<Button variant="destructive">Delete</Button>
<Button variant="ghost">Cancel</Button>
```

---

## Migration from Custom Variables

If you had custom `--player-*` variables, here is the mapping:

| Old Custom | New Standard | Class |
|------------|--------------|-------|
| `--player-bg` | `--background` | `bg-background` |
| `--player-bg-elevated` | `--card` | `bg-card` |
| `--player-bg-highlight` | `--muted` | `bg-muted` |
| `--player-text` | `--muted-foreground` | `text-muted-foreground` |
| `--player-text-bright` | `--foreground` | `text-foreground` |
| `--player-accent` | `--primary` | `bg-primary` |
| `--avatar-color` | `--primary` | `bg-primary` |

---

## Checklist Before Styling

- [ ] Using semantic tokens (`bg-card`) instead of raw colors?
- [ ] Using Tailwind spacing scale instead of arbitrary values?
- [ ] Interactive elements have hover/focus/active states?
- [ ] Text has sufficient contrast?
- [ ] Using flexbox for layout?
- [ ] Focus states are accessible (ring-ring)?
