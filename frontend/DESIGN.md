---
version: alpha
name: Dundie
description: Warm paper, ink type and one glowing apricot sphere. Light theme only.
colors:
  primary: "#1f1a17"
  ink: "#1f1a17"
  white: "#ffffff"
  cream: "#fff9ee"
  muted: "#6b5f55"
  stone: "#8f8274"
  taupe: "#b8a998"
  umber: "#3a322c"
  line: "#e8e0d3"
  rule: "#d9cdba"
  sand: "#f6eedf"
  sand-deep: "#f1e8d8"
  warm: "#fbf3e4"
  accent: "#ff8a5b"
  accent-soft: "#ffc9af"
  accent-tint: "#ffd9c7"
  accent-wash: "#ffe6da"
  accent-peach: "#ffd3bf"
  accent-deep: "#a83c16"
  accent-orb: "#ffd2b8"
  sage-pale: "#e9eee5"
  sage: "#a8b5a0"
  sage-deep: "#4f5e49"
typography:
  # Fluid sizes are listed at their maximum. The clamp() values are in "Theme CSS".
  giant: { fontFamily: Inter Variable, fontSize: 280px, fontWeight: 300, lineHeight: 1, letterSpacing: -0.05em }
  display: { fontFamily: Inter Variable, fontSize: 176px, fontWeight: 300, lineHeight: 1, letterSpacing: -0.05em }
  page-title: { fontFamily: Inter Variable, fontSize: 88px, fontWeight: 400, lineHeight: 1, letterSpacing: -0.04em }
  cta: { fontFamily: Inter Variable, fontSize: 88px, fontWeight: 400, lineHeight: 1, letterSpacing: -0.035em }
  headline: { fontFamily: Inter Variable, fontSize: 68px, fontWeight: 400, lineHeight: 1.02, letterSpacing: -0.04em }
  heading: { fontFamily: Inter Variable, fontSize: 56px, fontWeight: 400, lineHeight: 1.05, letterSpacing: -0.035em }
  accordion: { fontFamily: Inter Variable, fontSize: 32px, fontWeight: 400, lineHeight: 1.2, letterSpacing: -0.03em }
  quote: { fontFamily: Inter Variable, fontSize: 30px, fontWeight: 400, lineHeight: 1.5, letterSpacing: -0.02em }
  subheading: { fontFamily: Inter Variable, fontSize: 28px, fontWeight: 400, lineHeight: 1.15, letterSpacing: -0.03em }
  reply: { fontFamily: Inter Variable, fontSize: 26px, fontWeight: 400, lineHeight: 1.5, letterSpacing: -0.02em }
  reply-sm: { fontFamily: Inter Variable, fontSize: 24px, fontWeight: 400, lineHeight: 1.5, letterSpacing: -0.02em }
  card-title: { fontFamily: Inter Variable, fontSize: 22px, fontWeight: 500, letterSpacing: -0.02em }
  lead: { fontFamily: Inter Variable, fontSize: 17px, fontWeight: 400, lineHeight: 1.6 }
  body: { fontFamily: Inter Variable, fontSize: 16px, fontWeight: 400, lineHeight: 1.6 }
  ui: { fontFamily: Inter Variable, fontSize: 15px, fontWeight: 400, lineHeight: 1.55 }
  caption: { fontFamily: Inter Variable, fontSize: 14px, fontWeight: 400 }
  small: { fontFamily: Inter Variable, fontSize: 13px, fontWeight: 400 }
  label: { fontFamily: Inter Variable, fontSize: 12px, fontWeight: 500, letterSpacing: 0.12em }
  code: { fontFamily: ui-monospace, fontSize: 14px, fontWeight: 400, lineHeight: 1.9 }
rounded:
  chip: 10px
  tile: 14px
  popover: 16px
  card: 20px
  full: 9999px
spacing:
  # gutter, panel and showcase are fluid; listed at their maximum.
  gutter: 48px
  panel: 36px
  showcase: 56px
  section: 48px
  section-mobile: 40px
  page-max: 1200px
  lead-max: 460px
motion:
  hover: { duration: 150ms, timingFunction: "cubic-bezier(0.4, 0, 0.2, 1)" }
  accordion: { duration: 300ms, timingFunction: "cubic-bezier(0, 0, 0.2, 1)" }
  sphere: { duration: 4000ms, timingFunction: ease-in-out }
components:
  page: { backgroundColor: "{colors.cream}", textColor: "{colors.ink}", width: "{spacing.page-max}" }
  button-dark: { backgroundColor: "{colors.ink}", textColor: "{colors.white}", rounded: "{rounded.full}", height: 48px, padding: 0 24px }
  button-light: { backgroundColor: "{colors.white}", textColor: "{colors.ink}", rounded: "{rounded.full}", height: 48px, padding: 0 24px }
  card: { backgroundColor: "{colors.white}", textColor: "{colors.ink}", rounded: "{rounded.card}", padding: 28px }
  icon-tile: { backgroundColor: "{colors.sand}", textColor: "{colors.ink}", rounded: "{rounded.tile}", size: 52px }
  announcement-bar: { backgroundColor: "{colors.sand}", textColor: "{colors.ink}", typography: "{typography.caption}", height: 46px }
  section-dark: { backgroundColor: "{colors.ink}", textColor: "{colors.cream}" }
  tab: { backgroundColor: "{colors.ink}", textColor: "{colors.cream}", rounded: "{rounded.full}", height: 44px, padding: 0 20px }
  tab-selected: { backgroundColor: "{colors.white}", textColor: "{colors.ink}", rounded: "{rounded.full}", height: 44px }
  segment: { backgroundColor: "{colors.sand}", textColor: "{colors.muted}", rounded: "{rounded.full}", height: 44px }
  segment-selected: { backgroundColor: "{colors.ink}", textColor: "{colors.white}", rounded: "{rounded.full}", height: 44px }
  tag: { backgroundColor: "{colors.white}", textColor: "{colors.ink}", rounded: "{rounded.full}", padding: 10px 18px }
  bubble: { backgroundColor: "{colors.warm}", textColor: "{colors.ink}", typography: "{typography.reply}", rounded: "{rounded.card}", padding: 20px 22px 22px }
  correction-chip: { backgroundColor: "{colors.white}", textColor: "{colors.ink}", rounded: "{rounded.full}", height: 34px, padding: 0 14px }
  terminal: { backgroundColor: "{colors.ink}", textColor: "{colors.cream}", typography: "{typography.code}", rounded: "{rounded.card}" }
---

# Dundie design system

This file is self-contained: copy it to the root of another project and build from it. The YAML above holds the token values, the prose says how to use them, and "Theme CSS" and "Logo" hold code to paste. In this repo the source of truth is `src/styles/global.css`; if the two disagree, fix this file.

## Overview

Dundie looks like a printed page with one warm light on it. The page is cream, the type is near-black brown, and the structure is thin beige lines. The only saturated thing is an apricot sphere, which stands for the voice on the other end of the call.

- **Calm.** Large type at regular weight. Size and tight tracking carry emphasis, not bold.
- **Two-tone headings.** Every main heading has an ink line followed by a stone line. This is the most recognisable pattern in the system.
- **One accent.** Apricot marks what is live, current or corrected. It is never a button fill.
- **Light only.** There is no dark theme. One ink section per page gives contrast.

## Colors

| Role | Tokens |
| --- | --- |
| Page and surfaces | `cream` page, `white` cards, `sand` tiles and bars, `sand-deep` stronger fills and inner borders, `warm` bubbles and hover |
| Text | `ink` main, `muted` secondary, `umber` long answers and policy text, `stone` second heading line |
| Lines | `line` solid borders, `rule` dotted separators, `umber` borders on ink |
| On ink | `white` headings, `cream` body, `line` lead text, `taupe` second heading line and labels |
| Accent | `accent` live dots, bars, cursor line; `accent-soft` chip border; `accent-tint` and `accent-peach` highlights; `accent-wash` corrected word; `accent-deep` links in long text and small arrows; `accent-orb` gradient highlight |
| Second voice | `sage-pale`, `sage`, `sage-deep`: the user's sphere, and `sage-deep` for the user's words beside it |

`primary` is an alias of `ink`, included because the format requires it. It has no CSS variable.

Contrast, measured with the WCAG formula:

| Pair | Ratio | Use |
| --- | --- | --- |
| `ink` on `cream` | 16.45 | Any text |
| `muted` on `cream` / `sand` | 5.90 / 5.37 | Any text |
| `accent-deep` on `cream` | 6.03 | Any text |
| `taupe` on `ink` | 7.52 | Any text |
| `stone` on `cream` | 3.57 | Only text of 24px or more, and decoration |
| `accent` on `cream` | 2.22 | Never text; decoration only |
| `accent` on `ink` | 7.42 | Any text, such as the terminal `$` |

## Typography

**Inter Variable** for everything, self-hosted from `@fontsource-variable/inter` with the Latin file preloaded. **System monospace** (`ui-monospace, "SF Mono", Menlo, Consolas`) for prompts, code, step numbers and feature tags.

- Weights: 300 for the giant decorative words, 400 for headings and body, 500 for card titles and labels, 600 for the wordmark and corrected words. Do not use 700.
- The bigger the type, the tighter the tracking: -0.02em at 22px up to -0.05em at display size. Body text has none.
- `heading` tracking relaxes to -0.03em, and `lead` drops to 16px, below 640px.
- Uppercase is only for the 12px `label` style, with +0.12em tracking.
- `giant` and `display` are decorative, in `line` colour, and hidden from screen readers. The real `h1` uses `headline`, or `page-title` on text pages.
- Text widths: lead 460px, answers 560px, policy text 680px.

## Layout

- **Frame:** one centred column, 1200px max, with a 1px `line` border on the left and right. The announcement bar sits outside it, full width.
- **Sections:** separated by a 1px `line` top border, padded 48px vertically (40px below 640px) and by `gutter` horizontally. The final call to action gets 120px.
- **Section header:** two-tone heading on the left, lead text on the right, aligned to the bottom, 36px above the content. It wraps to one column when narrow.
- **Wrapping:** prefer `flex-wrap` with a basis (280 to 480px) over breakpoints. Breakpoints used: 640px, 768px, and `nav` at 820px, where the nav becomes a scrolling second row.
- **Spacing:** 4px base. Common gaps are 10, 12, 20 and 56px; card padding is 28 to 36px.

## Elevation & Depth

Borders do most of the work; shadows are soft and rare.

| Token | Use |
| --- | --- |
| `shadow-card` | White cards, almost invisible |
| `shadow-popover` | A card floating over a gradient panel |
| `shadow-terminal` | The terminal window |
| `shadow-sphere` / `shadow-sphere-sm` | Apricot glow under the large / taupe spheres |
| `shadow-glow` | The orb in the header logo |

Spheres are radial gradients lit from the top left (38% 26%), with a paper-grain overlay at 40% opacity, multiply blend. Large gradient panels use the same grain at 35%. The grain is an SVG filter that must exist once per page (see "Theme CSS").

## Shapes

- Anything you press is a full pill. Accordion rows are the exception.
- Radii step down as things nest: card 20px, popover 16px, tile 14px, chip 10px.
- Circles are reserved for spheres, orbs and status dots.
- Solid 1px lines divide structure. Dotted 1px lines divide rows inside a list (FAQ, stats, policy).
- Dashed 1px `taupe` borders mean a waiting stage in a diagram.

## Motion & Micro-interaction

- **Buttons** lift 1px on hover. **Nav links** shrink to 0.9 and fade to 60% while pressed.
- **Accordions** animate `grid-template-rows` from `0fr` to `1fr` over 300ms while the text fades in. The chevron rotates 180 degrees.
- **Main sphere** breathes: scale 1 to 1.025, 4s, forever. One per page.
- **Live transcript** advances one word every 320ms and has a Pause button.
- **Typed prompt** reveals 4 characters every 22ms with a `▍` cursor.
- `prefers-reduced-motion` turns all of this off and shows the final state. Anything that moves by itself for more than 5 seconds needs a pause control.

## Voice & Content Strategy

- Plain, short and direct. Speak to "you". Contractions are fine.
- Headings are one sentence split in two: "Stop studying English. / Start speaking it.", "A conversation, / not a lesson."
- Say what does not work yet: "Not available yet", "coming soon". Every number has a source.
- Buttons say what happens: "View on GitHub", "Read the paper". Sentence case everywhere.
- **Dundie** is the product. **Eimy** is the teacher the user talks to, "she".
- Errors stay in character: "This page / wandered off."

## Components

Buttons, tabs and accordion rows share one focus style: a 2px `ink` outline with a 2 to 3px offset (`cream` on ink sections). Plain text links in the header and footer still use the browser default. Buttons and tabs are at least 44px high, except the transcript's 40px Pause button.

### Actions and navigation

- **Button** (`button-dark`, `button-light`): regular weight. Light has a 1px `line` border. Put dark first when the two sit together. Sizes:

  | Size | Height | Side padding | Text |
  | --- | --- | --- | --- |
  | `sm` | 44px | 16px | 14px |
  | `nav` | 44px | 20px | 15px |
  | `md` (default) | 48px | 24px | 16px |
  | `lg` | 56px | 32px | 17px |

- **Header:** 80px high. Logo, nav links in 15px with 30px gaps, one light button on the right. No background change on scroll.
- **Footer:** `line` top border. Full version has the logo and link columns with `muted` titles; the simple version is one row.
- **Announcement bar:** `sand`, centred 14px text, 14px orb in front.
- **Skip link:** dark pill, off-screen until focused.
- **Tabs** (`tab`, `tab-selected`): on ink, with an `umber` border that turns `taupe` on hover. Arrow keys, Home and End move between them.
- **Segmented control** (`segment`, `segment-selected`): real radio inputs in a `sand` pill with 4px padding; the selected one is ink.

### Content

- **Section header:** `h2` in `heading`, with the second line in `stone` (`taupe` on ink), plus lead text and an optional button.
- **Card:** white, 1px `line` border, `card` radius, `shadow-card`.
- **Card grid:** one bordered white box split by `line` rules, not separate cards. Used for steps and features. Cells hold an icon tile, title, `muted` text and an optional mono tag.
- **Icon tile:** 52px `sand` square with a 26px icon.
- **Tag:** white pill with a `line` border, 14px. The first in a group may be ink.
- **FAQ row:** 17px question, chevron, dotted `line` below, `warm` background on hover. Rows open independently and the first starts open.
- **Large accordion:** titles in `accordion` size, `stone` when closed and `ink` when open. One open at a time.
- **Stat row:** `muted` label on the left, 36px value on the right, dotted `rule` above.
- **Terminal:** ink window with one `accent` dot and two `umber` dots, title in `taupe`, `$` in `accent`.

### Signature

- **Sphere:** apricot is the AI, sage is the user, taupe is an avatar. The hero pairs the two against giant pale words. Give it a text label when it carries meaning.
- **Orb:** the small flat version, 14 to 18px, for the logo and announcement bar.
- **Transcript bubble:** `warm` fill, `sand-deep` border, uppercase speaker label. The current word has an `accent-peach` background; corrected words are 600 weight on `accent-wash`; mistakes get a wavy `accent` underline.
- **Correction chip:** `accent-soft` border, old word struck through in `muted`, `accent-deep` arrow, new word at 600.
- **Timeline bar:** 52px high, `chip` radius. User is `sand-deep`, AI is ink, a short reply is `accent-tint`, a waiting stage is dashed.

### Icons

Outline icons on a 24px grid, 1.5px stroke, round caps and joins, `currentColor`. Use 1.8 to 2px strokes at 14 to 18px. Paths go inside `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">`. `call-solid` uses `fill="currentColor"` and no stroke instead.

```ts
export const icons = {
  call: { d: ["M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"] },
  "call-solid": {
    solid: true,
    d: [
      "M6.6 10.8a15 15 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.6a1 1 0 0 1-.25 1z",
    ],
  },
  mic: { d: ["M9 6a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0z", "M5 11a7 7 0 0 0 14 0M12 18v3"] },
  doc: { d: ["M7 3h7l5 5v13H7z", "M14 3v5h5M10 14l2 2 4-4"] },
  wave: { d: ["M4 12h2M8 8v8M12 5v14M16 8v8M20 12h-2"] },
  chat: { d: ["M4 5h16v11H9l-5 4z", "M8.5 10.5l2 2 4-4"] },
  flask: { d: ["M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3", "M8 15h8"] },
  clock: { d: ["M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0", "M12 7v5l3 2"] },
  check: { d: ["M5 12l5 5 9-10"] },
  chevron: { d: ["M6 9l6 6 6-6"] },
};
```

## Do's and Don'ts

- Do split main headings into an ink line and a stone line.
- Do keep apricot for spheres, live state and corrections.
- Do use one ink section per page at most.
- Do separate with lines before reaching for a shadow.
- Don't fill buttons with apricot, or set apricot text on a light background.
- Don't use `stone` for text below 24px. Use `muted`.
- Don't use pure black, cool greys or bold headings.
- Don't add new accent colours. Sage belongs to the user's sphere.
- Don't invert the palette into a dark theme; none has been designed.

## Logo

The mark is a lowercase "d": an apricot ball (the voice) against an ink stem. The full logo adds the word "Dundie" as outlined paths, so it needs no font.

| Version | Use | File in this repo |
| --- | --- | --- |
| Full logo | Light backgrounds | `public/dundie-logo.svg`, `public/dundie-logo.png` |
| Full logo, dark | Ink backgrounds; stem and word in `cream` | `public/dundie-logo-dark.svg` |
| Mark | Small or square spaces | `public/dundie-mark.svg` |
| App icon | Stores, manifest, touch icon | `public/dundie-app-icon.svg`, `public/dundie-app-icon-512.png` |
| Favicons | Browser tab | `public/favicon-32.png`, `public/favicon-180.png` |
| Header version | Site header and footer: an 18px orb, 9px gap, "Dundie" in 22px Inter 600 at -0.04em | `src/components/Logo.astro` |

- The site header uses the orb and live text, not the stem mark. Both are in use today; pick one per project and keep it.
- Suggested clear space: the width of the stem on every side. Suggested minimum height: 24px for the full logo, 16px for the mark.
- Keep the gradient as it is. Its last stop, `#F2764A`, exists only in the logo files.
- Do not recolour the ball, rotate the mark, or put the light version on ink.
- **Do not copy `public/favicon.svg`.** It is still the default Astro icon. Use the mark or app icon below.
- If two of these SVGs are inlined on one page, keep their gradient ids different.

Full logo. For the dark version, replace both `#1F1A17` fills with `#FFF9EE`:

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 446 120" width="892" height="240" role="img" aria-label="Dundie"><defs><radialGradient id="g1" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="#FFD2B8"/><stop offset=".7" stop-color="#FF8A5B"/><stop offset="1" stop-color="#F2764A"/></radialGradient></defs><circle cx="50" cy="70" r="40" fill="url(#g1)"/><rect x="82" y="8" width="22" height="102" rx="11" fill="#1F1A17"/><path d="M164.65625 110.0C185.9375 110.0 198.453125 96.828125 198.453125 74.984375C198.453125 53.28125 185.9375 40.15625 165.125 40.15625H141.03125V110.0ZM153.546875 99.171875V50.984375H164.375C178.671875 50.984375 186.125 59.0 186.125 74.984375C186.125 91.109375 178.671875 99.171875 164.046875 99.171875Z M223.43 110.65625C231.02375 110.65625 236.508125 107.0 239.64875 99.5L239.7425 110.0H251.320625V57.59375H239.08625V88.296875C239.08625 95.890625 234.39875 100.296875 227.93 100.296875C221.555 100.296875 217.664375 96.078125 217.664375 89.046875V57.59375H205.476875V90.921875C205.476875 103.53125 212.64875 110.65625 223.43 110.65625Z M272.125625 79.296875C272.125625 71.703125 276.813125 67.296875 283.32875 67.296875C289.70375 67.296875 293.5475 71.515625 293.5475 78.546875V110.0H305.735V76.671875C305.735 64.0625 298.61 56.9375 287.82875 56.9375C280.14125 56.9375 274.70375 60.6875 271.61 68.046875L271.469375 57.59375H259.938125V110.0H272.125625Z M333.665 110.9375C342.711875 110.9375 346.743125 105.5 348.665 101.703125H349.415V110.0H361.368125V40.15625H349.180625V66.265625H348.665C346.79 62.5625 342.94625 56.9375 333.618125 56.9375C321.524375 56.9375 312.055625 66.453125 312.055625 83.890625C312.055625 101.09375 321.243125 110.9375 333.665 110.9375ZM336.993125 100.90625C328.836875 100.90625 324.524375 93.6875 324.524375 83.84375C324.524375 74.09375 328.743125 66.96875 336.993125 66.96875C345.00875 66.96875 349.415 73.625 349.415 83.84375C349.415 94.0625 344.915 100.90625 336.993125 100.90625Z M369.93875 110.0H382.12625V57.59375H369.93875ZM376.0325 50.1875C379.923125 50.1875 383.1575 47.1875 383.1575 43.484375C383.1575 39.78125 379.923125 36.828125 376.0325 36.828125C372.141875 36.828125 368.954375 39.78125 368.954375 43.484375C368.954375 47.1875 372.141875 50.1875 376.0325 50.1875Z M413.90000000000003 111.078125C425.57187500000003 111.078125 433.72812500000003 105.5 436.25937500000003 97.015625L425.05625000000003 94.71875C423.41562500000003 99.171875 419.38437500000003 101.515625 414.04062500000003 101.515625C406.21250000000003 101.515625 400.91562500000003 96.546875 400.58750000000003 87.21875H437.05625000000003V83.375C437.05625000000003 65.0 425.90000000000003 56.9375 413.10312500000003 56.9375C398.10312500000003 56.9375 388.44687500000003 68.0 388.44687500000003 84.125C388.44687500000003 100.53125 398.10312500000003 111.078125 413.90000000000003 111.078125ZM400.63437500000003 78.921875C401.19687500000003 71.9375 405.69687500000003 66.5 413.15000000000003 66.5C420.41562500000003 66.5 424.49375000000003 71.421875 425.19687500000003 78.921875Z" fill="#1F1A17"/></svg>
```

Mark:

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="240" height="240" role="img" aria-label="Dundie"><defs><radialGradient id="g3" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="#FFD2B8"/><stop offset=".7" stop-color="#FF8A5B"/><stop offset="1" stop-color="#F2764A"/></radialGradient></defs><circle cx="50" cy="70" r="40" fill="url(#g3)"/><rect x="82" y="8" width="22" height="102" rx="11" fill="#1F1A17"/></svg>
```

App icon:

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" role="img" aria-label="Dundie"><defs><radialGradient id="g4" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="#FFD2B8"/><stop offset=".7" stop-color="#FF8A5B"/><stop offset="1" stop-color="#F2764A"/></radialGradient></defs><rect width="512" height="512" rx="112" fill="#1F1A17"/><g transform="translate(86 78) scale(3.0)"><circle cx="50" cy="70" r="40" fill="url(#g4)"/><rect x="82" y="8" width="22" height="102" rx="11" fill="#FFF9EE"/></g></svg>
```

## Theme CSS

An exact copy of `src/styles/global.css`, for Tailwind CSS 4. It needs `tailwindcss` and `@fontsource-variable/inter`. Without Tailwind, move the `@theme` variables to `:root`, move the keyframes out of it, define `--color-white: #fff`, and turn each `@utility name` into a `.name` class.

```css
@import "tailwindcss";
@import "@fontsource-variable/inter/wght.css";

/* Palette and type from the Dundie design (ds/dundie/tokens). Light theme only. */
@theme {
  --color-cream: #fff9ee;
  --color-ink: #1f1a17;
  --color-muted: #6b5f55;
  --color-line: #e8e0d3;
  --color-rule: #d9cdba;
  --color-sand: #f6eedf;
  --color-sand-deep: #f1e8d8;
  --color-warm: #fbf3e4;
  --color-stone: #8f8274;
  --color-taupe: #b8a998;
  --color-umber: #3a322c;
  --color-accent: #ff8a5b;
  --color-accent-soft: #ffc9af;
  --color-accent-tint: #ffd9c7;
  --color-accent-wash: #ffe6da;
  --color-accent-peach: #ffd3bf;
  --color-accent-deep: #a83c16;
  --color-accent-orb: #ffd2b8;
  --color-sage-pale: #e9eee5;
  --color-sage: #a8b5a0;
  --color-sage-deep: #4f5e49;

  --spacing-gutter: clamp(20px, 4vw, 48px);
  --spacing-panel: clamp(20px, 3vw, 36px);
  --spacing-showcase: clamp(24px, 5vw, 56px);
  --breakpoint-nav: 820px;
  --container-lead: 460px;
  --radius-card: 20px;
  --radius-tile: 14px;
  --radius-chip: 10px;

  --text-small: 0.8125rem;
  --text-ui: 0.9375rem;
  --text-lead: 1.0625rem;
  --text-card-title: 1.375rem;
  --text-heading: clamp(2.125rem, 4.4vw, 3.5rem);
  --text-headline: clamp(2.5rem, 5.2vw, 4.25rem);
  --text-subheading: 1.75rem;
  --text-giant: clamp(5.5rem, 22vw, 17.5rem);
  --text-display: clamp(4.5rem, 13.5vw, 11rem);
  --text-page-title: clamp(2.75rem, 6.4vw, 5.5rem);
  --text-cta: clamp(2.625rem, 6.4vw, 5.5rem);
  --text-accordion: clamp(1.5rem, 2.6vw, 2rem);
  --text-quote: clamp(1.375rem, 3vw, 1.875rem);
  --text-reply: clamp(1.25rem, 2.6vw, 1.625rem);
  --text-reply-sm: clamp(1.25rem, 2.4vw, 1.5rem);

  --tracking-huge: -0.05em;
  --tracking-display: -0.04em;
  --tracking-heading: -0.035em;
  --tracking-title: -0.03em;
  --tracking-snug: -0.02em;
  --tracking-label: 0.12em;

  --shadow-terminal: 0 24px 60px rgb(11 11 11 / 0.18);
  --shadow-popover: 0 20px 50px rgb(11 11 11 / 0.18);
  --shadow-card: 0 1px 2px rgb(11 11 11 / 0.03), 0 14px 40px rgb(11 11 11 / 0.05);
  --shadow-sphere: 0 40px 90px -20px rgb(255 138 91 / 0.5);
  --shadow-sphere-sm: 0 8px 20px -6px rgb(255 138 91 / 0.6);
  --shadow-glow: 0 0 12px rgb(255 138 91 / 0.6);

  --font-sans: "Inter Variable", system-ui, sans-serif;
  --font-mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace;

  --animate-sphere: sphere 4s ease-in-out infinite;
  @keyframes sphere {
    0%,
    100% {
      transform: scale(1);
    }
    50% {
      transform: scale(1.025);
    }
  }
}

@layer base {
  /* Anchor links glide to their section. Skipped when the user asks for less motion. */
  @media (prefers-reduced-motion: no-preference) {
    html {
      scroll-behavior: smooth;
    }
  }
  body {
    margin: 0;
    background: var(--color-cream);
    font-family: var(--font-sans);
    -webkit-font-smoothing: antialiased;
  }
}

/* Section frame: top rule and the page's horizontal padding. */
@utility sec {
  border-top: 1px solid var(--color-line);
  padding: 48px clamp(20px, 4vw, 48px);
  @media (max-width: 640px) {
    padding-top: 40px;
    padding-bottom: 40px;
  }
}

@utility card {
  background: var(--color-white);
  border: 1px solid var(--color-line);
  border-radius: var(--radius-card);
  box-shadow: var(--shadow-card);
}

@utility orb {
  background-image: radial-gradient(circle at 35% 30%, var(--color-accent-orb), var(--color-accent) 70%);
}
@utility sphere-apricot {
  background-image: radial-gradient(
    circle at 38% 26%,
    var(--color-white) 0%,
    var(--color-accent-soft) 30%,
    var(--color-accent) 68%,
    var(--color-accent-deep) 100%
  );
  box-shadow: var(--shadow-sphere);
}
@utility sphere-sage {
  background-image: radial-gradient(
    circle at 38% 26%,
    var(--color-white) 0%,
    var(--color-sage-pale) 30%,
    var(--color-sage) 68%,
    var(--color-sage-deep) 100%
  );
}
@utility sphere-taupe {
  background-image: radial-gradient(
    circle at 38% 26%,
    var(--color-white),
    var(--color-taupe) 30%,
    var(--color-taupe) 70%,
    var(--color-umber)
  );
  box-shadow: var(--shadow-sphere-sm);
}
```

Put the grain filter once in the page body. Spheres and gradient panels refer to it by id:

```html
<svg width="0" height="0" style="position: absolute" aria-hidden="true">
  <defs>
    <filter id="grain" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" stitchTiles="stitch"></feTurbulence>
      <feColorMatrix type="saturate" values="0"></feColorMatrix>
    </filter>
  </defs>
</svg>
```

A sphere is then:

```html
<div class="sphere-apricot animate-sphere relative size-40 rounded-full motion-reduce:animate-none">
  <span class="absolute inset-0 overflow-hidden rounded-full">
    <svg aria-hidden="true" class="size-full opacity-40 mix-blend-multiply">
      <rect width="100%" height="100%" filter="url(#grain)"></rect>
    </svg>
  </span>
</div>
```

## Using this in another project

1. Copy this file to the project root and tell its coding agent to read it before any UI work.
2. Paste the theme CSS, install Inter, and add the grain filter to the layout.
3. Save the logo SVGs above as files, and export the PNG favicons from the app icon.
4. Build in this order: page frame, button, section header, card, sphere. Everything else combines these.
5. If the project is a different product, replace the logo, the names Dundie and Eimy, and the sample copy. Keep the tokens and patterns.
6. Check focus outlines, reduced motion and the contrast table before release.
