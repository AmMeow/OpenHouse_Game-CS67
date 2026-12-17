# OpenHouse_Game-CS67 — Doodle Blade: Christmas Boss Battle (Beta)

เกม Action Boss Battle ควบคุมด้วยกล้องเว็บแคม (Computer Vision) ธีมคริสต์มาส — วาดอาวุธคู่กายกลางอากาศแล้วสะบัดมือปราบ **ซานต้าทมิฬ 2 ร่าง**!

## วิธีเล่น (Quick Start)
```powershell
# ดับเบิลคลิก run_game.bat หรือรัน:
..\.venv\Scripts\python.exe main.py
```

## วิธีรัน Automated Visual QA Loop
```powershell
# 1. รัน Logic Unit Tests
..\.venv\Scripts\python.exe -c "import tests.test_game_logic as t; [getattr(t, f)() for f in dir(t) if f.startswith('test_')]; print('ALL PASSED')"

# 2. รัน Headless Visual QA (แคปภาพครบทุกหน้าจอลง qa_runs/latest/screenshots/)
..\.venv\Scripts\python.exe tests\run_visual_qa.py
```

## โครงสร้างโปรเจค
- `src/` — โค้ดตัวเกมแบบแยกโมดูล (`config`, `audio`, `tracking`, `entities`, `ui`, `game`)
- `tests/` — ชุด Unit Test และสคริปต์ Headless Visual QA Runner
- `docs/` — เอกสารวิจัยโมเดลจับท่าทาง + บันทึกการพัฒนา (ซิงค์กับ `Game_doc/`)
- `qa_runs/QA_MEMORY.md` — สมุดจดบั๊กถาวรสำหรับ Visual QA Loop
- `.agents/skills/` — AI Agent Skills 4 ตัว (`game-ux-ui-design`, `python-cv-gamedev`, `visual-qa-loop`, `presentation-doc`)
