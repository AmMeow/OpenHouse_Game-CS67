---
name: visual-qa-loop
description: Automated Visual QA Test Loop for OpenHouse_Game-CS67. Runs unit tests and headless scripted gameplay, captures screenshots of every state, inspects images visually, logs bugs to QA_MEMORY.md, fixes them, and repeats until clean.
---

# Visual QA Test Loop Skill

Use this skill whenever asked to test, verify, polish, or run an automated QA loop on the game.

## Loop Procedure

### Step 1: Read Persistent Memory
- Read `qa_runs/QA_MEMORY.md` first to review previously discovered bugs, regression rules, and open items.

### Step 2: Run Logic Tests (`pytest`)
- Execute:
  ```powershell
  ..\.venv\Scripts\python.exe -m pytest tests/ -v
  ```
- If any unit test fails, diagnose and fix before moving to visual QA.

### Step 3: Run Headless Visual Scenario Runner
- Execute:
  ```powershell
  ..\.venv\Scripts\python.exe tests/run_visual_qa.py
  ```
- This runs scripted gameplay across all states (`TITLE`, `FORGE`, `AWAKEN`, `BATTLE_STAGE1`, `BATTLE_LASER`, `BATTLE_STAGE2`, `VICTORY`, `GAMEOVER`) and all 4 elements, saving PNG screenshots and `telemetry.json` under `qa_runs/latest/`.

### Step 4: Inspect Telemetry & Screenshots
- Read `qa_runs/latest/telemetry.json` to check for exceptions, impossible HP/damage values, missing state transitions, or balance anomalies.
- Use `read_file` on every key PNG screenshot in `qa_runs/latest/screenshots/` and visually check:
  1. **Text & Thai Font:** Any clipped vowels, overlapping labels, or text overflowing panels?
  2. **Layout & Alignment:** Are buttons, HUD bars, and banners properly centered with safe margins?
  3. **Gameplay Visuals:** Are custom weapons rendered cleanly on hand? Are boss forms, shield, projectiles, and lasers clearly visible?
  4. **Contrast:** Is everything readable against the dark/camera background?

### Step 5: Record Findings in `qa_runs/QA_MEMORY.md`
- Append a dated run entry listing:
  - Pass/Fail status of tests
  - Any visual or logic defects found (with screenshot filename)
  - Root cause & fix applied
  - Regression guard rule so the bug never returns

### Step 6: Fix & Re-Verify
- If any issue was found, fix the code, add a regression test in `tests/` if applicable, and **repeat from Step 2** until a full run passes with zero defects.
