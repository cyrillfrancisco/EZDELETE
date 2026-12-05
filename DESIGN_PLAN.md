# EZDELETE — Design Plan (Crystal Glass Edition)

## Brief
**Product:** Tinder-style media deleter — swipe left to delete, right to keep
**Audience:** People with cluttered camera rolls/photo folders who want a fast, satisfying way to clean up
**Primary Job:** Make deleting hundreds of photos/videos feel quick, tactile, and fun
**Theme:** Crystal glass / glassmorphism — frosted translucent surfaces over a dark animated gradient

---

## Color Palette

| Name | Hex | Role |
|------|-----|------|
| `INK` | `#0b0f19` | Deep near-black blue base (86–91% opaque so the desktop faintly shows through) |
| `INK_SECOND` | `#121826` | Slightly lighter gradient stop |
| `GLASS_SURFACE` | `rgba(255,255,255,0.07)` | Frosted panel fill |
| `GLASS_SURFACE_HOVER` | `rgba(255,255,255,0.12)` | Hover/active state |
| `GLASS_BORDER` | `rgba(255,255,255,0.16)` | Thin glass edge |
| `GLASS_BORDER_BRIGHT` | `rgba(255,255,255,0.32)` | Bright hover edge |
| `GLASS_TEXT` | `#e8eaf6` | Soft white primary text |
| `GLASS_MUTED` | `#94a3b8` | Slate-muted secondary text |

### Semantic accents (glass-tinted)

| Name | Hex | Role |
|------|-----|------|
| `DELETE` | `#ef4444` | Destructive action |
| `DELETE_HOVER` | `#f87171` | Hover |
| `DELETE_PRESS` | `#dc2626` | Pressed |
| `KEEP` | `#10b981` | Constructive action |
| `KEEP_HOVER` | `#34d399` | Hover |
| `KEEP_PRESS` | `#059669` | Pressed |
| `ACCENT` | `#8b5cf6` | Crystal purple — guide badges, highlights, progress start |

---

## Typography
- **Display:** bundled Space Grotesk if present in `fonts/`, otherwise system fallback
- **Body:** bundled DM Sans if present, otherwise system fallback
- Display weights: 300 / 400 / 500 / 600 / 700
- Display is used for the title, card titles, guide steps, and action buttons; body for copy, stats, and hints
- Antialiasing preferred; tabular-ish alignment on stats

---

## Layout

### Welcome screen
Top-right Exit button → title → subtitle → "How it works" button → three glass hint cards → keyboard hints → Get Started → footer. Left-aligned chrome with a centered hero; generous vertical rhythm.

### Main screen
Top bar (folder name, Choose Folder, Exit) → gradient progress bar → centered media viewer → stats line → action controls. The media stage breathes; chrome stays compact and left/right aligned.

### Quick Guide dialog
A single compact glass card with four always-visible step rows (number badge, icon, title, description) and a Got it button — no scrolling, so the whole guide is readable at a glance.

---

## Radii & Elevation
- Buttons: 16px
- Cards / panels: 26px
- Media viewer: 38px
- Soft drop shadows (blur 20–36, downward offset) give the glass panels depth
- Panels use a top-to-bottom white gradient (`0.10 → 0.03` alpha) for a glass sheen

---

## Motion & Feedback
- Welcome entrance: staggered opacity fade, 450ms, OutCubic
- Background: two slowly drifting radial "light orbs" (purple + green)
- Media swipe: physics drag with rotation capped at ±15°, spring-back on release
- Swipe labels: oversized **DELETE** / **KEEP** text bleeding off the edges, fading in with drag distance
- Hold-to-repeat on Delete / Keep / Undo: fires once on press, then repeats after ~380ms at ~130ms intervals
- Hover, delete, keep, undo, confirm, nothing-to-undo, start and exit each have a generated theme sound (runtime WAV tones via `QSoundEffect`)

---

## Copy & Voice
- Sentence case, conversational, never corporate
- Active verbs on buttons
- Em dashes for separation
- "Heads up — nothing to undo right now." when undo has no history (instead of silently jumping back)

---

## Interaction Notes
- Deletes are staged in a pending list; files are only removed on **Confirm**
- **Ctrl+Z** / Undo restores the last staged action; history is cleared after Confirm so it can't revert committed deletes
- Files go to the Recycle Bin via `send2trash`, with a `.ezdelete_trash` folder fallback
- Recursive folder scan; images and videos; HEIC/HEIF via `pillow-heif`
- Keyboard shortcuts: ← Delete, → Keep, Ctrl+Z Undo, Esc Quit
- Frameless translucent window, draggable from anywhere, with an explicit Exit button

---

## Publish Checklist
- [x] `.gitignore` (Python caches, OS junk, generated trash)
- [x] `LICENSE` (MIT)
- [x] `README.md` with features, install, usage, controls
- [x] `requirements.txt`
- [x] `fonts/.gitkeep` explaining optional custom fonts
- [x] `EZDELETE.bat` and `run.py` launchers
- [x] Design plan matches the shipped UI
