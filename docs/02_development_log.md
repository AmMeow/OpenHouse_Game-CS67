# 02. บันทึกการเติบโตของโปรเจค (Development Log & Presentation Summary)

> เอกสารสรุปลำดับขั้นตอนการพัฒนา **OpenHouse_Game-CS67 (Doodle Blade: Christmas Boss Battle)**
> สำหรับติดตามความก้าวหน้าและใช้อธิบายกระบวนการทำงานตอนนำเสนอ

---

## ช่วงที่ 0: ศึกษาต้นแบบเดิม (`Save_Work/weapon_boss_game.py`)
- **สิ่งที่ทำ:** วิเคราะห์โค้ดต้นแบบเดิม (ไฟล์เดียว 1,419 บรรทัด) เพื่อเข้าใจระบบ MediaPipe Hands, การวาดอาวุธ, ระบบธาตุทั้ง 4 และบอส 2 ร่าง
- **ปัญหาที่ค้นพบจากต้นแบบ:**
  1. โค้ดทั้งหมดอยู่ในไฟล์เดียว ขยายต่อยากและเทสต์อัตโนมัติไม่ได้
  2. กดปุ่ม `1-4` ระหว่างสู้สามารถเปลี่ยนธาตุเพื่อรีเลือดเต็มได้ (Exploit)
  3. `last_valid_hand_pos` ไม่เคยถูกอัปเดต ทำให้เวลาหามือไม่เจอบอสเล็งจุดเดิมตลอด
  4. `total_damage_dealt` ไม่ถูกรีเซ็ตเมื่อเริ่มรอบใหม่
  5. ใช้ `dt = 0.033` แบบ Hardcode ทำให้ความเร็วเกมเพี้ยนตาม FPS ของเครื่อง
  6. คำอธิบายธาตุไม่ตรงกับโค้ด (ICE ไม่ได้สโลว์กระสุน, THUNDER Crit จริงเป็น 63% แต่เขียน 55%)

---

## ช่วงที่ 1: วางรากฐานพื้นที่งานใหม่, เอกสารวิจัยโมเดล และ AI Skills
- **พื้นที่งานใหม่:** สร้างโฟลเดอร์สะอาด `OpenHouse_Game-CS67` แยกจาก `Save_Work` และผูก Git กับ `https://github.com/AmMeow/OpenHouse_Game-CS67.git`
- **วิจัยโมเดลจับท่าทาง & กล้องวัดความลึก:** สรุปไว้ใน `docs/01_tracking_models_and_depth_roadmap.md`
  - **Beta:** ใช้ MediaPipe + **One-Euro Filter** (ลดมือสั่นโดยไม่หน่วง)
  - **อนาคต (ยืนเล่นครึ่งตัว + กล้อง Depth):** ออกแบบ `BaseTracker` แยกไว้เพื่อให้สลับเป็น **RTMLib (`Wholebody` 133 จุด)** และรับค่าความลึก `depth_m` จากกล้อง RealSense/Orbbec ได้ทันทีโดยไม่ต้องรื้อโค้ดเกม
- **เพิ่ม AI Skills 4 ตัวลงใน Git (`.agents/skills/`):**
  1. `game-ux-ui-design` — แนวคิดออกแบบ UX/UI สำหรับเกมหน้าบูธ Open House (ฟอนต์ไทย, ระยะมอง 1.5–2.5 ม., Game Feel)
  2. `python-cv-gamedev` — มาตรฐานโครงสร้างโค้ด Python CV (Real `dt`, Tracker Abstraction, State Hygiene)
  3. `visual-qa-loop` — ระบบทดสอบอัตโนมัติแบบแคปจอ → ตรวจภาพ → จดลง `QA_MEMORY.md` → แก้ไข → วนซ้ำ
  4. `presentation-doc` — แนวทางสรุปเอกสารสำหรับนำเสนอ
- **กฎการทำงานร่วมกัน (`AGENTS.md`):** เน้นถามตอบตกลงกันก่อนลงมือ, สรุปเข้าใจง่าย, และจดพัฒนาการทุกช่วง

---

## ช่วงที่ 2: สร้างตัวเกม Beta ธีมคริสต์มาสแบบแยกโมดูล (Modular Architecture)
- **โครงสร้างไฟล์ใหม่ใน `src/`:**
  - `src/config.py` — พาเลตต์สีธีมคริสต์มาส (แดงซานต้า-ทอง-เขียวมรกต-ฟ้าน้ำแข็ง) และสเตตัส 4 ธาตุ
  - `src/audio.py` — ระบบเสียง SFX สังเคราะห์ (`numpy` + `sounddevice`) มีเสียงฟัน, คริ, โล่, โดนตี, เลเซอร์, แฟนแฟร์ โดยไม่ต้องหาไฟล์ MP3
  - `src/tracking/` — ชั้นแยกตัวจับมือ (`BaseTracker`, `OneEuroFilter`, `MediaPipeHandTracker`, `MockScriptedTracker`)
  - `src/entities/boss.py` — **บอสซานต้าวายร้าย 2 ร่าง:**
    - ร่าง 1: **ซานต้าทมิฬ (Dark Santa Claus)** — หมวกซานต้า หนวดขาว ตาเรืองแสง ยิงลูกบอลคริสต์มาสระเบิด + ลำแสงดาวเหนือ
    - ร่าง 2: **มหาจอมมารซานต้าเหมันต์ (Krampus Santa Overlord)** — เขากวางเรนเดียร์ ปีกคลั่ง เกราะหิมะ + ฝนกล่องของขวัญระเบิด + ลำแสงดาวเหนือคู่
  - `src/entities/weapon.py` & `effects.py` — ระบบสกัดอาวุธที่วาด + หิมะตกโปรยปราย + Screen Shake
  - `src/ui/renderer.py` — เรนเดอร์ฟอนต์ไทยชัดระดับบูธ Open House
  - `src/game.py` — Engine หลักที่ใช้ `dt` จริง แก้บั๊กจากต้นแบบครบทั้ง 5 จุด และรองรับการรันแบบ Headless เพื่อเทสต์
- **จุดขายตอนนำเสนอ:** แยกส่วน "ตัวจับท่าทาง (Tracking)" ออกจาก "ลอจิกเกม (Engine)" ทำให้ทั้ง **สลับโมเดล/กล้อง Depth ในอนาคตได้** และ **ทำ Automated Bot Test ได้โดยไม่ต้องนั่งแกว่งมือหน้ากล้องเอง**

---

## ช่วงที่ 3: รัน Automated Visual QA Loop (รอบที่ 1 & รอบที่ 2)
- **รอบที่ 1:**
  - รัน Logic Unit Tests (`tests/test_game_logic.py`): **ผ่าน 6/6**
  - รัน Headless Visual QA (`tests/run_visual_qa.py`): แคปจอครบ 8 เหตุการณ์ (`01_title.png` – `08_gameover.png`)
  - **ตรวจภาพเจอ 3 บั๊กจริง:** (1) ข้อความดาเมจค้างทับหน้า Victory, (2) ตัวซานต้าและตัวเลขดาเมจลอยทับแถบ HP บอส, (3) ข้อความเกราะหิมะชิดแถบสีฟ้าเกินไป
  - จดบันทึกทั้งหมดลง `qa_runs/QA_MEMORY.md` และแก้ไขทันที
- **รอบที่ 2:**
  - รันซ้ำและเปิดตรวจภาพทั้ง 4 จุดที่แก้ → **ผ่าน 100% (0 บั๊ก)**

---

## ก้าวถัดไป (Next Milestones)
- [ ] ทดลองเล่นจริงกับกล้องเว็บแคม (`run_game.bat`) เพื่อจูนความรู้สึกตอนสะบัดฟันและวาดอาวุธ
- [ ] เพิ่มฟีเจอร์เฉพาะบูธ Open House (เช่น โหมด 2 มือ / ท่าไม้ตาย / หน้าต่างตั้งค่าความไว)
- [ ] ทดสอบอัปเกรด Tracker เป็น **RTMLib WholeBody** สำหรับการยืนเล่นครึ่งตัว และเชื่อม **Depth Camera**

---

## ช่วงที่ 4: Phase A — ระบบคะแนนอาเคด, TOP 5 Leaderboard และปรับ UX/UI สบายตา
- **สิ่งที่เพิ่ม:**
  - `src/leaderboard.py` — ระบบคำนวณคะแนนอาเคด (ดาเมจ + Max Combo + โบนัสเคลียร์ + ความเร็ว + HP เหลือ), จัดเกรดอาเคด (`S+`, `S`, `A`, `B`, `C`), และบันทึกสถิติถาวรลง `data/scores.json`
  - **หน้า `TITLE` 2 คอลัมน์แบบตู้เกมอาเคด:** ซ้ายแสดงชื่อเกมและกติกากระชับ 3 ข้อ, ขวาแสดง **TOP 5 LEADERBOARD** ดึงดูดคนหน้าบูธ
  - **หน้า `VICTORY` / `GAMEOVER` พิมพ์ชื่อบันทึกสถิติ:** โชว์เกรดตัวใหญ่ (`RANK S+`) + ช่องพิมพ์ชื่อ 3–10 ตัวอักษร + กด `ENTER` บันทึกแล้วไฮไลต์อันดับของตัวเองบนตาราง TOP 5 ทันที
  - **กล่อง `SCORE` & `TIME` มุมบนขวา** ระหว่างสู้บอส
- **สิ่งที่ปรับปรุงตามฟีดแบ็ก:**
  - ลดความแรง Screen Shake ลง ~60% (จำกัดไม่เกิน 3–5px และปิดสั่นในหน้าเมนู) เพื่อให้ดูสบายตาไม่เวียนหัว
  - กระชับข้อความทุกหน้าจอให้สั้นและดูเป็นเกมอาเคดมากขึ้น (`STAGE 1/2 | DARK SANTA`, `HP 71 / 85`, `x3 COMBO`)
- **การทดสอบ (Visual QA Loop รอบที่ 3):**
  - เพิ่ม Unit Tests `tests/test_leaderboard.py` → รันรวม **9/9 ผ่านทั้งหมด**
  - แคปและตรวจภาพหน้าจอทั้งระบบ (รวมถึงตอนพิมพ์ชื่อ `AMMEOW` และหลังกด Enter ขึ้นอันดับ `#1`) → **ผ่าน 100% (0 บั๊ก)**

---

## ช่วงที่ 5: อัปเกรดสถาปัตยกรรมสู่ Python CV Backend + Web Pixel-Art Arcade Frontend (Art-Team Ready)
- **สาเหตุที่เปลี่ยน:** การวาดบอส/กระสุน/UI ด้วยรูปทรงเรขาคณิตของ OpenCV (`cv2.circle`, `cv2.rectangle`) ทำให้ภาพดูแข็งและจัด UI ยาก จึงแยกส่วนแสดงผลออกมาเป็น **Web Frontend (HTML5 Canvas 60 FPS + CSS UI)** และใช้ **Python Backend** ทำเฉพาะ AI จับท่าทาง + API Leaderboard
- **สิ่งที่สร้างเพิ่ม:**
  - `backend/server.py` — เซิร์ฟเวอร์ Python ที่เปิดหน้าเว็บเกม (`http://127.0.0.1:5500`), ให้บริการ REST API `/api/leaderboard`, และสตรีมพิกัดมือจาก MediaPipe ผ่าน WebSocket (`ws://127.0.0.1:8765`)
  - `web/index.html`, `web/css/arcade.css`, `web/js/game.js` — ตัวเกม Pixel Art Arcade 60 FPS พร้อม Web Audio Chiptune SFX, รองรับทั้งกล้องจับมือและเมาส์, มี TOP 5 Leaderboard + Name Entry
  - **Pixel Art Sprite จริง (`web/assets/sprites/`):** เจนภาพและตัดพื้นหลังโปร่งใสด้วย `backend/prepare_sprites.py` ได้แก่ `santa_stage1.png`, `santa_stage2.png`, `bg_winter_night.png`, `ornament_bomb.png`, `cursed_orb.png`, `gift_meteor.png`
  - **ระบบรองรับทีม Art (`web/assets/manifest.json` + `03_art_asset_guide.md`):** ทีม Art สามารถนำไฟล์ `.png` ใหม่มาวางทับและรีเฟรชหน้าเว็บได้ทันทีโดยไม่ต้องแก้โค้ดแม้แต่บรรทัดเดียว
  - `run_web_game.bat` — ตัวเปิดเกมเว็บ + กล้องจับมืออัตโนมัติในคลิกเดียว (เปลี่ยนพอร์ตจาก 8080 เป็น 5500 หลังตรวจเจอ Windows WinError 10013)

---

## ช่วงที่ 6: ย้ายกลับมา Python ล้วนด้วย Pygame-CE 60 FPS + Pixel Art Sprites (Zero-Hop Architecture)
- **บทเรียนจากการทดสอบจริง (จุดขายตอนนำเสนอ CS67!):**
  - จากการทดลองเปรียบเทียบระหว่าง WebSocket + Web กับ Python ล้วน พบว่า **Python Process เดียวจับมือเสถียรและหน่วงน้อยกว่า (Zero-Hop Latency)**, ซ้อนภาพกล้องจริงจางๆ ด้านหลังได้ทันที, และพร้อมต่อกล้อง Depth / RTMLib ในอนาคตได้ตรงกว่า
  - จึงนำจุดแข็งของทั้งสองโลกมารวมกัน: **Python ล้วน + Pygame-CE 60 FPS + Pixel Art Sprites & `assets/manifest.json`** (เก็บความสวยระดับเกมอินดี้ + ทีม Art เปลี่ยนไฟล์ภาพได้โดยไม่ต้องแก้โค้ด)
- **สิ่งที่สร้างและปรับปรุง:**
  - `src/assets.py` — โหลดภาพ Pixel Art จาก `assets/manifest.json` แบบ Data-Driven + สร้างภาพ Hurt-Flash อัตโนมัติ
  - `src/ui/pygame_ui.py` — ระบบ UI + ฟอนต์ไทย native บน Pygame-CE (ไม่ต้องแปลง OpenCV↔PIL ทุกเฟรม เร็วกว่าเดิมมาก)
  - `src/pygame_game.py` & `main.py` — ตัวเกม 60 FPS เต็มรูปแบบ พร้อมปุ่ม `[V]` สลับเปิด/ปิดภาพกล้องเว็บแคมจางๆ ด้านหลัง
  - เก็บกวาดไฟล์ทดลอง `web/` และ `backend/` ออกให้โปรเจคสะอาดเป็นระบบ
- **การทดสอบ (Visual QA Loop รอบที่ 4):**
  - Unit Tests ผ่าน **9/9**
  - รัน Pygame-CE Headless Visual QA (`SDL_VIDEODRIVER=dummy`) และเปิดตรวจภาพทั้ง 4 ฉากสำคัญ (`TITLE`, `BATTLE Stage 1`, `BATTLE Stage 2`, `VICTORY`) → **ผ่าน 100% (0 บั๊ก)**

---

## ช่วงที่ 7: แต่งเพลง 8-bit คริสต์มาส 4 แชนแนลใน Python + ระบบสลับเพลงอัตโนมัติ
- **สิ่งที่เพิ่ม:**
  - `scripts/generate_chiptune_bgm.py` — ตัวสังเคราะห์เพลง 8-bit 4 แชนแนลสไตล์ NES (Pulse Lead + Arpeggio + Triangle Bass + Noise กลอง/กระดิ่งเลื่อนหิมะ)
  - สร้างไฟล์เพลงจริง 3 เพลงใน `assets/audio/`: `bgm_menu.wav` (132 BPM), `bgm_boss1.wav` (156 BPM Dark Santa), `bgm_boss2.wav` (176 BPM Krampus Overlord)
  - เพิ่ม `MusicManager` ใน `src/audio.py` เล่นเพลงวนลูปผ่าน `pygame.mixer.music` เปลี่ยนเพลงอัตโนมัติตามด่าน (เมนู → ร่าง 1 → ร่าง 2) พร้อมปุ่ม `[M]` ปิด/เปิดเสียงเพลง และรองรับการนำไฟล์ `.mp3`/`.ogg`/`.wav` อื่นมาวางทับได้ทันที

---

## ช่วงที่ 8: Full 8-Bit Retro Overhaul (UI + บอส + ท่าโจมตี + เพลงชนะ)
- **เพลงประกอบครบ 4 แทร็กเต็ม (33–58 วิ):** เพิ่ม `bgm_victory.wav` (33.3 วิ แฟนแฟร์ 8-bit ชัยชนะคริสต์มาส) และขยายเพลงเมนู/บอส 1/บอส 2 เป็น 32–40 ห้อง (~54–58 วิ) พร้อมท่อน Intro/A/B/C/Climax
- **บอสและอาวุธ 8-bit แท้:** แปลง `santa_stage1.png` และ `santa_stage2.png` เป็นกริด 64×64 พิกเซล จำกัดพาเลตต์สีสไตล์ NES + ขอบดำ 1px (`scripts/convert_bosses_8bit.py`) และแปลงอาวุธที่ผู้เล่นวาดเป็น 8-bit อัตโนมัติ
- **UI 8-bit เต็มรูปแบบ (`src/ui/pygame_ui.py`):** กรอบเหลี่ยมขั้นบันไดสไตล์ NES RPG, แถบ HP แบบแบ่งบล็อกสไตล์ Mega Man, ปุ่มนูนอาเคด, ฟอนต์คมไม่เบลอ (`antialias=False`)
- **เอฟเฟกต์ท่าโจมตี 8-bit (`src/pygame_game.py`):** คมดาบพิกเซล + ดาวประกาย `+`, สายฟ้าบล็อกพิกเซล, เกราะหิมะแปดเหลี่ยมพิกเซล, ลำแสงเลเซอร์ 8-bit ลายแถบ + สะเก็ดพิกเซล
- **Visual QA Loop รอบที่ 5:** Unit Tests ผ่าน 9/9 + ตรวจภาพแคปจอทั้ง 4 ฉากสำคัญ → **ผ่าน 100% (0 บั๊ก)**

---

## ช่วงที่ 9: Arcade Gameplay & Booth-Ready Polish Pack
- **ระบบเกมเพลย์ใหม่:**
  - **กล่องของขวัญโบนัสสีเขียว (`BonusGift` + `bonus_gift.png`):** ลอยผ่านกลางฉากเป็นระยะ ฟันแตกแล้วฮีล **+15 HP + 500 คะแนน + +1 Combo**
  - **ระบบหลบเฉียด (`GRAZE +50`):** แนว Bullet-Hell อาเคด ขยับมือหลบเฉียดกระสุนบอสได้คะแนนพิเศษ + ประกายไฟ + เสียงติ๊ก
  - **ระดับความยาก `NORMAL` / `HARDCORE (x1.5)`:** เลือกได้จากหน้าแรก (กด `[TAB]` หรือแตะปุ่ม) โหมด Hardcore บอสโจมตีไวขึ้น 22%, กระสุนไวขึ้น 18%, แรงขึ้น 25% แต่คะแนนคูณ **x1.5**!
- **8-Bit Game Feel & ความพร้อมหน้าบูธ Open House:**
  - **Hitstop (0.04s)** ตอนติดคริและทำลายเกราะหิมะ + **เสียงฟันไล่โน้ตสูงขึ้นตาม Combo 12 ระดับ** (`SoundManager.play_slash`)
  - **ไฟประดับคริสต์มาส 8-bit กะพริบบนขอบจอ** + แอนิเมชันบอสซานต้าเด้งจังหวะ (Squash & Stretch)
  - **ปุ่มแตะด้วยมือ/เมาส์ไร้คีย์บอร์ด:** แตะปุ่ม `START`, `NORMAL/HARDCORE`, `CLEAR`, `FINISH`, `PLAY AGAIN` ได้ตรงๆ
  - **กด `[F]` สลับเต็มจอ (Fullscreen)** สำหรับจอทีวี/โปรเจกเตอร์หน้าบูธ
- **Visual QA Loop รอบที่ 6:** Unit Tests ผ่าน **10/10** + จับและแก้บั๊ก `UnboundLocalError` ทันที + ตรวจภาพแคปจอผ่าน 100%

---

## ช่วงที่ 10: Master Volume Slider 8-bit & Swept Blade Hitbox + i-frames
- **แถบปรับเสียง 8-bit (`VOL [-] ▓▓▓▓▓▓▓░░░ [+]`):** มุมบนซ้ายคุม Master Volume ทั้ง BGM และ SFX พร้อมกัน คลิกลาก/แตะปุ่ม หรือกด `-` / `+` ได้ตลอดเวลา
- **อัปเกรด Hitbox แบบมืออาชีพ (`src/physics.py`):**
  - **Swept Blade Segment Collision:** เช็คการชนตามแนวใบดาบจริง (ด้าม→ปลาย) + เส้นทางที่มือสะบัดผ่านจากเฟรมก่อน (Anti-Tunneling สะบัดเร็วแค่ไหนก็ไม่ทะลุบอสหรือกล่องโบนัส)
  - **i-frames 0.8 วินาที + Core Hurtbox 6px:** กะพริบตัวหลังโดนตี ป้องกันเลือดหายวูบทีเดียวหลายลูก
  - **โหมด `[H]` Hitbox Debug Overlay:** เปิด/ปิดเส้นแนวใบดาบสีเขียว, วงบอส/กระสุนสีแดง, จุด Core สีขาว, และวง Graze สีฟ้า สำหรับจูนเกมและโชว์พรีเซนต์ CS67
- **Visual QA Loop รอบที่ 7:** Unit Tests ผ่าน **14/14** (เพิ่ม `tests/test_physics_and_volume.py`) + ตรวจภาพ `01_title.png` และ `05_hitbox_debug.png` ผ่าน 100%
