"""Procedural 4-channel NES-style 8-bit Christmas Arcade BGM generator.

Generates 3 seamlessly looping .wav tracks in OpenHouse_Game-CS67/assets/audio/:
  1. bgm_menu.wav   - 132 BPM Festive Winter Village Arcade (C Major)
  2. bgm_boss1.wav  - 156 BPM Dark Santa Boss Battle (D Minor)
  3. bgm_boss2.wav  - 176 BPM Krampus Santa Overlord Final Boss (E Harmonic Minor)
"""

import os
import wave
import numpy as np

SR = 22050
OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "assets", "audio"))
os.makedirs(OUT_DIR, exist_ok=True)

NOTE_MAP = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def note_freq(name: str) -> float:
    if not name or name == "-":
        return 0.0
    if len(name) >= 3 and name[1] in ("#", "b"):
        pitch, octave = name[:2], int(name[2:])
    else:
        pitch, octave = name[0], int(name[1:])
    midi = (octave + 1) * 12 + NOTE_MAP[pitch]
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def pulse_wave(freq: float, n_samples: int, duty: float = 0.25, vol: float = 0.22, decay: float = 5.0) -> np.ndarray:
    if freq <= 0:
        return np.zeros(n_samples, dtype=np.float32)
    t = np.arange(n_samples, dtype=np.float32) / SR
    phase = (t * freq) % 1.0
    w = np.where(phase < duty, 1.0, -1.0).astype(np.float32)
    env = np.exp(-t * decay).astype(np.float32)
    # Soft click-free release
    fade = min(64, n_samples // 4)
    if fade > 0:
        env[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return w * env * vol


def triangle_wave(freq: float, n_samples: int, vol: float = 0.28) -> np.ndarray:
    if freq <= 0:
        return np.zeros(n_samples, dtype=np.float32)
    t = np.arange(n_samples, dtype=np.float32) / SR
    phase = (t * freq) % 1.0
    w = (4.0 * np.abs(phase - 0.5) - 1.0).astype(np.float32)
    fade = min(48, n_samples // 4)
    if fade > 0:
        w[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return w * vol


def drum_hit(kind: str, n_samples: int, vol: float = 0.16) -> np.ndarray:
    t = np.arange(n_samples, dtype=np.float32) / SR
    if kind == "K":  # Punchy 8-bit kick
        freq = 145.0 * np.exp(-t * 28.0) + 38.0
        phase = np.cumsum(freq) / SR
        return (np.sin(2 * np.pi * phase) * np.exp(-t * 24.0) * vol * 1.5).astype(np.float32)
    if kind == "S":  # Crisp 8-bit snare
        noise = np.random.uniform(-1.0, 1.0, n_samples).astype(np.float32)
        return (noise * np.exp(-t * 28.0) * vol).astype(np.float32)
    if kind == "B":  # Sparkling sleigh bell!
        bell = (
            np.sin(2 * np.pi * 3520 * t)
            + 0.7 * np.sin(2 * np.pi * 4698 * t)
            + 0.5 * np.random.uniform(-1.0, 1.0, n_samples)
        )
        return (bell * np.exp(-t * 22.0) * vol * 0.45).astype(np.float32)
    return np.zeros(n_samples, dtype=np.float32)


def render_track(bpm: float, lead, arp, bass, drums, duty_lead=0.25, duty_arp=0.125, lead_decay=4.5):
    step_sec = 60.0 / bpm / 4.0  # 16th-note grid
    step_len = int(round(SR * step_sec))
    total_steps = len(lead)
    buf = np.zeros(total_steps * step_len, dtype=np.float32)

    for i in range(total_steps):
        s0 = i * step_len
        s1 = s0 + step_len
        n_lead = lead[i]
        n_arp = arp[i % len(arp)]
        n_bass = bass[i % len(bass)]
        d_ch = drums[i % len(drums)]

        if n_lead != "-":
            # Hold across trailing '-' sustain steps up to 4 steps
            hold = 1
            while i + hold < total_steps and lead[i + hold] == "-" and hold < 3:
                hold += 1
            dur_n = min(len(buf) - s0, hold * step_len)
            buf[s0:s0 + dur_n] += pulse_wave(note_freq(n_lead), dur_n, duty=duty_lead, vol=0.20, decay=lead_decay)

        if n_arp != "-":
            buf[s0:s1] += pulse_wave(note_freq(n_arp), step_len, duty=duty_arp, vol=0.11, decay=11.0)

        if n_bass != "-":
            buf[s0:s1] += triangle_wave(note_freq(n_bass), step_len, vol=0.26)

        if d_ch != "-":
            buf[s0:s1] += drum_hit(d_ch, step_len, vol=0.15)

    # Soft master limiter & normalize to clean -3dB
    peak = float(np.max(np.abs(buf))) + 1e-6
    buf = np.tanh(buf / peak * 1.15) * 0.72
    return (buf * 32767.0).astype(np.int16)


def save_wav(filename: str, pcm: np.ndarray):
    path = os.path.join(OUT_DIR, filename)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Generated {path} ({len(pcm) / SR:.1f}s)")


def build_all():
    # ---------------------------------------------------------
    # 1. MENU / FORGE BGM: 132 BPM Festive Winter Arcade (C Major)
    # ---------------------------------------------------------
    menu_lead = [
        # Bar 1-2 (C -> G)
        "E5", "-", "E5", "-", "E5", "-", "-", "-", "E5", "-", "E5", "-", "E5", "-", "-", "-",
        "E5", "-", "G5", "-", "C5", "-", "D5", "-", "E5", "-", "-", "-", "G5", "-", "E5", "-",
        # Bar 3-4 (F -> C -> G)
        "F5", "-", "F5", "-", "F5", "-", "F5", "-", "F5", "-", "E5", "-", "E5", "-", "E5", "-",
        "E5", "-", "D5", "-", "D5", "-", "E5", "-", "D5", "-", "-", "-", "G5", "-", "-", "-",
        # Bar 5-6 (Am -> F -> G -> C)
        "A5", "-", "G5", "-", "E5", "-", "C5", "-", "F5", "-", "E5", "-", "D5", "-", "C5", "-",
        "D5", "-", "E5", "-", "G5", "-", "B5", "-", "C6", "-", "-", "-", "G5", "-", "-", "-",
        # Bar 7-8 (Joyful turnaround)
        "A5", "-", "F5", "-", "C6", "-", "A5", "-", "G5", "-", "E5", "-", "C5", "-", "E5", "-",
        "D5", "-", "F5", "-", "B5", "-", "G5", "-", "C6", "-", "-", "-", "-", "-", "-", "-",
    ]
    menu_arp = [
        "C4", "E4", "G4", "C5", "C4", "E4", "G4", "C5", "G3", "B3", "D4", "G4", "G3", "B3", "D4", "G4",
        "F3", "A3", "C4", "F4", "C4", "E4", "G4", "C5", "G3", "B3", "D4", "G4", "G3", "D4", "G4", "B4",
    ]
    menu_bass = [
        "C2", "-", "C3", "-", "G2", "-", "C3", "-", "C2", "-", "C3", "-", "G2", "-", "C3", "-",
        "F2", "-", "F3", "-", "C2", "-", "C3", "-", "G2", "-", "G3", "-", "G2", "-", "B2", "-",
    ]
    menu_drums = ["K", "-", "B", "-", "S", "-", "B", "-", "K", "-", "B", "B", "S", "-", "B", "-"]
    save_wav("bgm_menu.wav", render_track(132, menu_lead, menu_arp, menu_bass, menu_drums, duty_lead=0.25, lead_decay=4.0))

    # ---------------------------------------------------------
    # 2. BOSS STAGE 1 (DARK SANTA): 156 BPM Intense 8-bit Rock (D Minor)
    # ---------------------------------------------------------
    b1_lead = [
        # Bar 1-2 (Dm aggressive winter riff)
        "D5", "-", "F5", "A5", "G5", "-", "F5", "-", "E5", "-", "C#5", "-", "A4", "-", "-", "-",
        "D5", "-", "F5", "A5", "Bb5", "-", "A5", "-", "G5", "-", "F5", "-", "E5", "-", "-", "-",
        # Bar 3-4 (Bb -> C -> Dm heroic climb)
        "Bb5", "-", "A5", "G5", "F5", "-", "D5", "-", "C5", "-", "E5", "G5", "C6", "-", "Bb5", "-",
        "A5", "-", "G5", "F5", "E5", "-", "C#5", "-", "D5", "-", "-", "-", "A5", "-", "-", "-",
        # Bar 5-6 (Gm -> A7 tension)
        "G5", "A5", "Bb5", "-", "G5", "-", "D5", "-", "A5", "G5", "F5", "-", "E5", "-", "C#5", "-",
        "D5", "E5", "F5", "G5", "A5", "-", "F5", "-", "E5", "-", "A5", "-", "C#6", "-", "-", "-",
        # Bar 7-8 (Climax drop)
        "D6", "-", "C6", "-", "Bb5", "-", "A5", "-", "G5", "-", "F5", "-", "E5", "-", "D5", "-",
        "E5", "-", "F5", "-", "G5", "-", "A5", "-", "D5", "-", "-", "-", "-", "-", "-", "-",
    ]
    b1_arp = [
        "D4", "F4", "A4", "D5", "D4", "F4", "A4", "D5", "A3", "C#4", "E4", "A4", "A3", "C#4", "E4", "A4",
        "Bb3", "D4", "F4", "Bb4", "C4", "E4", "G4", "C5", "D4", "F4", "A4", "D5", "A3", "E4", "A4", "C#5",
    ]
    b1_bass = [
        "D2", "D3", "D2", "D3", "D2", "D3", "F2", "G2", "A2", "A3", "A2", "A3", "G2", "F2", "E2", "C#2",
        "Bb1", "Bb2", "Bb1", "Bb2", "C2", "C3", "C2", "C3", "D2", "D3", "F2", "A2", "A2", "G2", "F2", "E2",
    ]
    b1_drums = ["K", "-", "B", "K", "S", "-", "B", "-", "K", "K", "B", "-", "S", "-", "B", "S"]
    save_wav("bgm_boss1.wav", render_track(156, b1_lead, b1_arp, b1_bass, b1_drums, duty_lead=0.50, lead_decay=5.0))

    # ---------------------------------------------------------
    # 3. BOSS STAGE 2 (KRAMPUS OVERLORD): 176 BPM 8-bit Metal Finale (E Harmonic Minor)
    # ---------------------------------------------------------
    b2_lead = [
        # Bar 1-2 (Blazing E harmonic minor shred)
        "E5", "G5", "B5", "E6", "D#6", "-", "B5", "-", "C6", "B5", "A5", "G5", "F#5", "-", "D#5", "-",
        "E5", "F#5", "G5", "A5", "B5", "-", "E6", "-", "F#6", "-", "D#6", "-", "B5", "-", "-", "-",
        # Bar 3-4 (Gothic winter storm descent)
        "C6", "-", "B5", "A5", "G5", "-", "E5", "-", "A5", "-", "G5", "F#5", "E5", "-", "D#5", "-",
        "B4", "E5", "G5", "B5", "D#6", "-", "B5", "-", "E6", "-", "-", "-", "B5", "-", "-", "-",
        # Bar 5-6 (Double-time arpeggio fury)
        "G5", "B5", "E6", "B5", "G5", "B5", "E6", "B5", "F#5", "A5", "D#6", "A5", "F#5", "A5", "D#6", "A5",
        "E5", "G5", "C6", "G5", "D#5", "F#5", "B5", "F#5", "E5", "G5", "B5", "E6", "G6", "-", "F#6", "-",
        # Bar 7-8 (Brutal finale turnaround)
        "E6", "-", "D#6", "E6", "C6", "-", "B5", "-", "A5", "-", "G5", "A5", "F#5", "-", "D#5", "-",
        "E5", "F#5", "G5", "A5", "B5", "C6", "D#6", "F#6", "E6", "-", "-", "-", "-", "-", "-", "-",
    ]
    b2_arp = [
        "E4", "G4", "B4", "E5", "E4", "G4", "B4", "E5", "C4", "E4", "G4", "C5", "B3", "D#4", "F#4", "B4",
        "A3", "C4", "E4", "A4", "B3", "D#4", "F#4", "B4", "E4", "G4", "B4", "E5", "B3", "F#4", "B4", "D#5",
    ]
    b2_bass = [
        "E2", "E2", "E3", "E2", "E2", "E2", "G2", "B2", "C2", "C2", "C3", "C2", "B1", "B1", "D#2", "F#2",
        "A1", "A1", "A2", "A1", "B1", "B1", "B2", "B1", "E2", "E2", "G2", "B2", "B2", "A2", "G2", "F#2",
    ]
    b2_drums = ["K", "K", "B", "K", "S", "K", "B", "K", "K", "K", "B", "S", "S", "K", "S", "B"]
    save_wav("bgm_boss2.wav", render_track(176, b2_lead, b2_arp, b2_bass, b2_drums, duty_lead=0.50, duty_arp=0.25, lead_decay=6.2))


if __name__ == "__main__":
    build_all()
