---
name: game-ux-ui-design
description: UX/UI design principles and visual ergonomics for webcam/motion-controlled arcade games (Open House booth ready), including Thai typography, HUD hierarchy, gesture affordances, and visual feedback.
---

# Game UX/UI Design Skill (Motion & Arcade Booth)

Use this skill whenever designing, reviewing, or modifying screens, HUDs, buttons, text layouts, visual effects, or player onboarding in **OpenHouse_Game-CS67**.

## 1. Open House Booth & Distance Readability
- **Viewing Distance (1.0m – 2.5m):** Players and spectators stand back from the screen.
  - Primary titles: `>= 34px` bold with dark outline/glow.
  - Action prompts & HUD numbers: `>= 20px`.
  - Secondary hints: `>= 16px`, never smaller than `15px`.
- **Safe Margins:** Keep all HUD elements at least `24px` away from canvas edges (`1280x720`).
- **Contrast First:** Camera feeds are noisy. Always place UI text and bars over a darkened translucent panel (`alpha >= 0.65`) or strong dark stroke (`2px` outline) so text stays readable in bright rooms.

## 2. Thai Typography Rules (PIL Rendering)
- Always use a verified Thai TTF font (`leelawdb.ttf` / `tahomabd.ttf`).
- Leave extra vertical padding (`+6px` top and bottom) in boxes and buttons to prevent Thai upper vowels (`ิ ี ึ ื ั ็`) and tone marks (`่ ้ ๊ ๋`) or lower vowels (`ุ ู`) from clipping or touching borders.
- Never place two text lines closer than `font_size * 1.45` pixels vertically.
- Avoid unsupported Unicode emojis in PIL default Thai fonts; draw crisp vector icons with OpenCV instead.

## 3. Motion-Control Ergonomics & Affordances
- **Large Hit Targets:** Any hand-selectable button (e.g., Element tabs, Finish button) must be at least `180x50px` with clear hover highlight + dwell/pinch feedback.
- **State Clarity:** The player must always know:
  1. Is my hand detected? (Visible glowing cursor + clear warning banner if lost)
  2. Am I currently drawing / pinching? (Cursor color/size change)
  3. Where is my hurtbox? (Bright core dot at hand center for fair dodging)
- **Telegraphing Attacks:** Every boss hazard (laser, meteor, spread) must telegraph clearly (`>= 0.9s` warning for lasers) with color-coded contrast (red/magenta = danger, cyan/green = safe/buff).

## 4. Game Feel ("Juice") Checklist
- Hit feedback: Damage numbers, elemental particles, brief boss hurt flash, and subtle screen shake on crits/phase transitions.
- Phase transition clarity: Clear banner + temporary breather/heal so players understand Stage 2 started.
- Zero ambiguity on end screens (`VICTORY` / `GAMEOVER`): Show total damage, weapon name, stage reached, and one-key restart prompt.
