# PDFuse Design System

The **approved homepage** is the single source of truth for PDFuse's visual language. Every tool page, modal, dropdown, table, and future feature (Steps 5–7) must reuse these tokens and components from [`web/src/styles.css`](web/src/styles.css) and [`web/src/components/`](web/src/components/).

> **Zero-cost & offline rule:** Never load fonts, icons, or CSS from external CDNs. Typography uses locally bundled `@fontsource-variable/inter` (OFL-1.1). Icons use `lucide-react` (ISC) and local inline SVGs.

---

## 1. Color Palette (CSS Variables)

| Token | Value | Usage |
| --- | --- | --- |
| `--bg` | `#FDFBF8` | Main app canvas, navbar, workspace background |
| `--surface` | `#FFFFFF` | Cards, panels, inputs, dropdowns, tables |
| `--surface-subtle` | `#FAF7F3` | Hover row, tab track, inset preview frame |
| `--surface-hover` | `#F5F1EC` | Button/menu hover background |
| `--primary` | `#F34F4F` | Primary CTAs, active nav underline, active tab, logo |
| `--primary-hover` | `#DF3F3F` | Primary hover state |
| `--primary-press` | `#CC3535` | Primary active/press state |
| `--primary-light` | `#FFF0EA` | Upload dropzone fill, soft badges |
| `--text-heading` | `#171717` | Headings, active nav, filenames, bold labels |
| `--text-body` | `#454545` | Body copy, dates, sizes |
| `--text-secondary` | `#737373` | Captions, table headers, helper notes |
| `--border` | `#D6D3D1` | Card, input, button, and table outer borders |
| `--border-subtle` | `#E2DFDB` | Navbar bottom border, table row dividers |
| `--border-strong` | `#BDB9B4` | Card hover border emphasis |

### Quick Tool Accent Colors (Icons & Active Tool Badges)

| Tool | Color |
| --- | --- |
| Merge PDF | `#ED4949` |
| Split PDF | `#285795` |
| Compress | `#608A50` |
| Edit PDF | `#74538D` |
| Convert | `#ED9700` |
| Scan & OCR | `#287C7C` |

---

## 2. Typography

- **Primary UI Font:** `"Inter Variable", "Inter", "Segoe UI", system-ui, -apple-system, sans-serif` (bundled offline via `@fontsource-variable/inter`).
- **Numeric alignment:** Use `.mono` (`font-family: var(--font-sans); font-variant-numeric: tabular-nums;`) for exact byte counts, IDs, and sizes — **never switch UI labels or numbers to a monospace font**. Only inline shell commands inside `<code>` use monospace.
- **Document preservation:** UI font styles apply strictly to application chrome. **Never override fonts or text formatting inside PDF documents.**

| Role | Size | Weight | Letter Spacing | Case |
| --- | --- | --- | --- | --- |
| Page Hero (`h1.hero-heading`) | `clamp(30px, 3.5vw, 48px)` | `800` | `-0.028em` | Sentence |
| Section Heading (`.section-title`) | `clamp(22px, 2.1vw, 29px)` | `750` | `-0.02em` | Sentence |
| Workspace Panel Heading (`.ws-panel__head h2`) | `18px` | `750` | `-0.018em` | Sentence |
| Card Heading (`.ws-card h3`) | `15px` | `700` | `-0.012em` | Sentence |
| Body / Table Rows | `15px–16.5px` | `450–700` | normal | Sentence |
| Controls / Secondary Buttons | `13px–14.5px` | `600` | normal | Sentence |

Avoid tiny `11px` ALL-CAPS tracked headings inside app panels.

---

## 3. Layout & Spacing

- **Centered container width:** `width: min(1380px, 88%)` on desktop, `92%` on tablet (`≤900px`), `calc(100% - 28px)` on mobile (`≤640px`).
- **Shared alignment:** `.navbar__inner`, `.page-container`, `.ws-toolbar__inner`, `.ws-grid`, and `.toast-bar__inner` all share the exact same container width so content edges line up vertically across every screen.
- **Card hierarchy:** White cards (`#FFFFFF`) with `1px solid var(--border)` and `14px` radius sit directly on the warm cream canvas (`#FDFBF8`). Never invert cards to cream inside flat white slabs.
- **Navigation bar:** `72px` height desktop (`62px` mobile), subtle `1px solid var(--border-subtle)` bottom border, `Tools` / `My files` active coral underline, gear settings popover, `DP` avatar.

---

## 4. Border Radii & Controls

- **Small (`--radius-sm`):** `8px` — badges, status tags, compact inputs.
- **Medium (`--radius-md`):** `10px` — `PrimaryButton`, `.ghost-btn`, toolbar inputs, tab track.
- **Large (`--radius-lg`):** `14px` — tool cards, recent files table, workspace cards, page cards.
- **XL (`--radius-xl`):** `16px` — homepage dashed upload dropzone.
- **Touch / Focus:** Minimum `40px` desktop control height (`44px` tap target on mobile). Focus ring: `outline: 2px solid var(--primary); outline-offset: 2px;`.

---

## 5. Motion & Accessibility

- Keep CSS transitions snappy (`150–200ms ease`).
- Respect `@media (prefers-reduced-motion: reduce)`.
- Do not introduce purple/blue gradients, glassmorphism, heavy drop shadows, or emoji icons.

---

## 6. Reusable Components Checklist

Before creating a new control in any future step, reuse:
- `Navbar` · `PDFuseLogo` · `SettingsMenu`
- `PrimaryButton` · `.ghost-btn` · `.icon-btn`
- `UploadDropzone` · `DocumentIllustration`
- `QuickTools` · `ToolCard`
- `RecentFiles` · `FileRow` · `FileActionMenu` · `EmptyState`
- `WorkspaceView` · `PageCard` · `AllToolsView`
