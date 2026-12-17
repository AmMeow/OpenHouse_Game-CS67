# OpenHouse_Game-CS67 — Doodle Blade: Christmas Boss Battle (Pygame-CE Pixel Arcade)

เกม Action Boss Battle ควบคุมด้วยกล้องเว็บแคม (**Python ล้วน + MediaPipe + Pygame-CE 60 FPS**) ธีมคริสต์มาส Pixel Art — วาดอาวุธคู่กายกลางอากาศแล้วสะบัดมือปราบ **ซานต้าทมิฬ 2 ร่าง** พร้อมระบบคะแนนและ **TOP 5 Leaderboard** ประจำบูธ!

## วิธีเล่น (Quick Start)
ดับเบิลคลิก `run_game.bat` หรือรัน:
```powershell
..\.venv\Scripts\python.exe main.py
```
- กด `[V]` เพื่อเปิด/ปิดภาพกล้องเว็บแคมจางๆ ด้านหลัง
- รองรับทั้ง **กล้องจับมือ (MediaPipe + One-Euro Filter)** และ **เมาส์**

## สำหรับทีม Art (`assets/`)
เปลี่ยนภาพตัวละคร ฉาก หรือกระสุนได้ทันทีโดยวางไฟล์ `.png` ทับใน `assets/sprites/` และปรับค่าใน `assets/manifest.json` โดยไม่ต้องแก้โค้ด (อ่านรายละเอียดที่ `docs/03_art_asset_guide.md`)

## วิธีรัน Automated Visual QA Loop
```powershell
# 1. Logic & Leaderboard Unit Tests
..\.venv\Scripts\python.exe -c "import tests.test_game_logic as t1, tests.test_leaderboard as t2; [getattr(m, f)() for m in (t1, t2) for f in dir(m) if f.startswith('test_')]; print('ALL 9 PASSED')"

# 2. Pygame-CE Headless Visual QA (แคปภาพครบทุกหน้าจอลง qa_runs/latest/screenshots/)
..\.venv\Scripts\python.exe tests\run_visual_qa.py
```
