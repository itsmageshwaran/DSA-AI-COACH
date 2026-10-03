# Design System & UI Guidelines

## 1. Philosophy
- **Clarity Before Decoration:** Content and learning tools must take precedence over visual flair.
- **Function Before Animation:** Use motion only when it communicates state, progression, or interaction.
- **Dark-First:** A refined, comfortable dark-mode interface designed for long learning and coding sessions.

## 2. Typography
- **Primary Font:** Inter (or similar clean sans-serif) for all UI text to ensure high legibility.
- **Monospace Font:** JetBrains Mono, Fira Code, or Cascadia Code for the code editor, terminal outputs, and inline code tags.
- **Hierarchy:** Strong contrast between headings (bold, bright), body text (muted), and metadata (small, low-opacity).

## 3. Color Palette
- **Backgrounds:** Deep, low-contrast grays/blacks (e.g., `#0F172A` or `#121212`).
- **Surfaces:** Slightly elevated grays for cards, sidebars, and modals to create depth without borders.
- **Accents:** 
  - Primary Action (Run/Submit): Refined Blue or Emerald.
  - Socratic Hints/Coach: Amber or Purple.
- **Semantic Colors:** 
  - Success (Passed Tests): Emerald green.
  - Error (Compilation/Runtime): Rose/Red.
  - Warning (Edge cases/Hints): Amber.

## 4. Components
- **Buttons:** Solid for primary actions, subtle borders/ghosts for secondary actions. Never use excessive glows or gradients.
- **Cards (Next Action / Topics):** Left accent borders indicating topic (e.g., Arrays=Blue, Strings=Purple). Meaningful hover states (slight translation + brightness).
- **Editor:** Monaco Editor customized to remove the minimap, increase line height, and soften the theme for reduced eye strain.
- **Modals:** Used sparingly (e.g., for Post-Submission Mastery updates). 

## 5. Interactions
- Progress bars fill smoothly to indicate mastery or hint reveals.
- Empty states must be meaningful—no blank screens. They should explain *why* it's empty and *what* to do next.
- Tooltips are used for icon-only buttons on desktop; mobile prioritizes labeled bottom tabs.
