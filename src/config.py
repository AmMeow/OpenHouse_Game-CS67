"""Configuration, Christmas theme palette, game states, and element definitions."""

CANVAS_WIDTH = 1280
CANVAS_HEIGHT = 720
WINDOW_TITLE = "Doodle Blade: Christmas Boss Battle (Beta)"
MAX_BATTLE_TIME = 180.0  # 3-minute arcade time limit per run

# Christmas Night Theme Colors (BGR for OpenCV)
COLOR_BG_DARK = (32, 18, 16)          # Deep winter midnight blue
COLOR_PANEL_BG = (42, 24, 22)         # Frosted dark navy panel
COLOR_BORDER = (90, 110, 145)         # Warm winter border
COLOR_CRIMSON = (45, 35, 220)         # Santa crimson red
COLOR_GOLD = (40, 210, 255)           # Festive gold
COLOR_PINE = (70, 165, 55)            # Christmas pine green
COLOR_FROST = (250, 220, 90)          # Icy frost cyan
COLOR_CYAN = (245, 215, 0)
COLOR_MAGENTA = (210, 30, 240)
COLOR_YELLOW = (0, 225, 255)
COLOR_WHITE = (255, 255, 255)
COLOR_GRAY = (150, 145, 160)
COLOR_DARK_GRAY = (48, 42, 58)
COLOR_RED = (50, 50, 255)
COLOR_GREEN = (60, 235, 95)
COLOR_PURPLE = (220, 60, 180)

# Colors (RGB for PIL Thai typography)
RGB_WHITE = (255, 255, 255)
RGB_GOLD = (255, 215, 60)
RGB_YELLOW = (255, 230, 40)
RGB_CYAN = (90, 225, 255)
RGB_CRIMSON = (255, 70, 80)
RGB_RED = (255, 65, 65)
RGB_GREEN = (80, 245, 115)
RGB_GRAY = (175, 170, 185)
RGB_ORANGE = (255, 150, 40)
RGB_PURPLE = (225, 110, 255)

# Game States
STATE_TITLE = "TITLE"
STATE_FORGE = "FORGE"
STATE_GRIP = "GRIP"
STATE_AWAKEN = "AWAKEN"
STATE_BATTLE = "BATTLE"
STATE_PHOTO = "PHOTO"
STATE_VICTORY = "VICTORY"
STATE_GAMEOVER = "GAMEOVER"

# 8-Bit Forge Paint Palette (name, RGB, BGR)
FORGE_PALETTE = [
    ("CRIMSON", (235, 55, 65), (65, 55, 235)),
    ("ORANGE", (255, 130, 35), (35, 130, 255)),
    ("GOLD", (255, 225, 45), (45, 225, 255)),
    ("EMERALD", (70, 235, 95), (95, 235, 70)),
    ("CYAN", (65, 220, 255), (255, 220, 65)),
    ("PURPLE", (205, 95, 255), (255, 95, 205)),
    ("WOOD", (165, 100, 45), (45, 100, 165)),
    ("SILVER", (235, 240, 250), (250, 240, 235)),
]

# 4 Festive Elements (Balanced & matching UI descriptions exactly)
ELEMENTS = {
    "FIRE": {
        "name_th": "เพลิงเตาผิง",
        "tag": "FIRE",
        "btn_text": "เพลิงเตาผิง [FIRE]",
        "color_bgr": (35, 95, 255),
        "color_rgb": (255, 95, 35),
        "max_hp": 100,
        "gimmick_name": "เผาผลาญ 25/0.5s + คลื่นเพลิงล้างกระสุนเมื่อติดคริ",
        "desc": "HP 100 | เผาผลาญ 25 ดาเมจทุก 0.5s + ติดคริระเบิดล้างกระสุนรอบซานต้า",
        "atk_bonus": 14,
        "crit_bonus": 0.07,  # 0.18 + 0.07 = 25%
    },
    "ICE": {
        "name_th": "เหมันต์คริสต์มาส",
        "tag": "ICE",
        "btn_text": "เหมันต์ [ICE]",
        "color_bgr": (255, 215, 50),
        "color_rgb": (50, 215, 255),
        "max_hp": 130,
        "gimmick_name": "สโลว์บอส+กระสุน 50% + เกราะหิมะบล็อกฟรี 1 ฮิต",
        "desc": "HP 130 (สายแทงค์) | เกราะหิมะบล็อกฟรี 1 ฮิต + สโลว์บอสและกระสุน 50%",
        "atk_bonus": 8,
        "crit_bonus": 0.10,  # 0.18 + 0.10 = 28%
    },
    "THUNDER": {
        "name_th": "สายฟ้าแสงเหนือ",
        "tag": "THUNDER",
        "btn_text": "สายฟ้า [THUNDER]",
        "color_bgr": (0, 235, 255),
        "color_rgb": (255, 235, 0),
        "max_hp": 85,
        "gimmick_name": "คริ 55% + ทะลวงบาเรีย 70% + สายฟ้าฟาด Combo x3+",
        "desc": "HP 85 (ว่องไว) | คริติคอล 55% ทะลุบาเรีย 70% + อสุนีบาตฟาดเมื่อ Combo x3+",
        "atk_bonus": 10,
        "crit_bonus": 0.37,  # 0.18 + 0.37 = 55% (matches description!)
    },
    "TOXIC": {
        "name_th": "พิษมิสเซิลโท",
        "tag": "TOXIC",
        "btn_text": "มิสเซิลโท [TOXIC]",
        "color_bgr": (70, 235, 95),
        "color_rgb": (95, 235, 70),
        "max_hp": 110,
        "gimmick_name": "สะสมพิษ 5 ชั้น (สูงสุด 15/0.5s) + ดูดเลือด 1 HP/ครั้ง",
        "desc": "HP 110 | พิษกัดกร่อนสูงสุด 5 ชั้น (15 ดาเมจ/0.5s) + ดูดเลือด 1 HP ทุกครั้งที่ฟัน",
        "atk_bonus": 5,
        "crit_bonus": 0.15,  # 0.18 + 0.15 = 33%
    },
}
