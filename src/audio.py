"""Zero-latency pygame.mixer SFX + Data-Driven BGM MusicManager.

Uses native pygame.mixer.Sound (16 channels) instead of sounddevice.play()
so rapid slashes, crits, grazes, and hits NEVER block or stutter the 60 FPS loop!
"""

import os
import numpy as np

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
AUDIO_DIR = os.path.join(PROJECT_ROOT, "assets", "audio")


def _ensure_mixer(sample_rate: int = 22050) -> bool:
    try:
        import pygame
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=sample_rate, size=-16, channels=1, buffer=512)
            pygame.mixer.set_num_channels(16)
        return True
    except Exception:
        return False


class MusicManager:
    """Plays looping BGM from assets/audio/ (supports .ogg, .mp3, .wav)."""

    def __init__(self, enabled: bool = True, volume: float = 0.42):
        self.enabled = enabled
        self.muted = False
        self.volume = volume
        self.current_track = None
        self._mixer_ready = _ensure_mixer() if self.enabled else False
        if self._mixer_ready:
            try:
                import pygame
                pygame.mixer.music.set_volume(self.volume)
            except Exception:
                self._mixer_ready = False

    def _find_track_path(self, track_name: str):
        for ext in (".ogg", ".mp3", ".wav"):
            p = os.path.join(AUDIO_DIR, f"{track_name}{ext}")
            if os.path.exists(p):
                return p
        return None

    def play_track(self, track_name: str):
        if not self._mixer_ready or track_name == self.current_track:
            return
        path = self._find_track_path(track_name)
        if not path:
            return
        try:
            import pygame
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(0.0 if self.muted else self.volume)
            pygame.mixer.music.play(-1)
            self.current_track = track_name
        except Exception:
            pass

    def set_volume(self, master_vol: float):
        self.volume = max(0.0, min(1.0, float(master_vol))) * 0.55
        if self._mixer_ready:
            try:
                import pygame
                pygame.mixer.music.set_volume(0.0 if self.muted else self.volume)
            except Exception:
                pass

    def toggle_mute(self):
        self.muted = not self.muted
        if self._mixer_ready:
            try:
                import pygame
                pygame.mixer.music.set_volume(0.0 if self.muted else self.volume)
            except Exception:
                pass


class SoundManager:
    """Zero-blocking procedural 8-bit SFX via pygame.mixer.Sound."""

    def __init__(self, enabled=True, sample_rate=22050, master_volume: float = 0.70):
        self.sample_rate = sample_rate
        self.master_volume = max(0.0, min(1.0, float(master_volume)))
        self.enabled = bool(enabled and _ensure_mixer(sample_rate))
        self._sounds = {}
        self._slash_combos = []
        if self.enabled:
            self._build_sounds()

    def _make_sound(self, float_wave: np.ndarray):
        import pygame
        pcm = np.clip(float_wave * 32767.0, -32767, 32767).astype(np.int16)
        snd = pygame.mixer.Sound(buffer=pcm.tobytes())
        snd.set_volume(self.master_volume)
        return snd

    def _build_sounds(self):
        sr = self.sample_rate
        t = np.linspace(0, 0.10, int(sr * 0.10), endpoint=False)
        noise = np.random.uniform(-1, 1, t.shape) * np.exp(-t * 28)
        tone = np.sin(2 * np.pi * (520 - 260 * t / 0.10) * t) * np.exp(-t * 20)
        self._sounds["slash"] = self._make_sound(0.25 * (0.6 * noise + 0.4 * tone))

        t = np.linspace(0, 0.18, int(sr * 0.18), endpoint=False)
        s = (np.sin(2 * np.pi * 880 * t) + 0.6 * np.sin(2 * np.pi * 1320 * t)) * np.exp(-t * 14)
        self._sounds["crit"] = self._make_sound(0.28 * s)

        t = np.linspace(0, 0.15, int(sr * 0.15), endpoint=False)
        s = (np.sin(2 * np.pi * 1100 * t) + 0.5 * np.sin(2 * np.pi * 1650 * t)) * np.exp(-t * 18)
        self._sounds["shield"] = self._make_sound(0.24 * s)

        t = np.linspace(0, 0.16, int(sr * 0.16), endpoint=False)
        s = np.sin(2 * np.pi * (160 - 90 * t / 0.16) * t) * np.exp(-t * 15)
        self._sounds["hurt"] = self._make_sound(0.34 * s)

        t = np.linspace(0, 0.28, int(sr * 0.28), endpoint=False)
        s = (np.sin(2 * np.pi * 240 * t) + 0.4 * np.sin(2 * np.pi * 485 * t)) * np.exp(-t * 6)
        self._sounds["laser"] = self._make_sound(0.26 * s)

        t = np.linspace(0, 0.36, int(sr * 0.36), endpoint=False)
        freqs = np.where(t < 0.12, 523.25, np.where(t < 0.24, 659.25, 783.99))
        s = np.sin(2 * np.pi * freqs * t) * np.exp(-np.mod(t, 0.12) * 10)
        self._sounds["fanfare"] = self._make_sound(0.26 * s)

        t = np.linspace(0, 0.05, int(sr * 0.05), endpoint=False)
        s = np.sin(2 * np.pi * 1760 * t) * np.exp(-t * 45)
        self._sounds["graze"] = self._make_sound(0.18 * s)

        t = np.linspace(0, 0.22, int(sr * 0.22), endpoint=False)
        freqs = np.where(t < 0.09, 987.77, 1318.51)
        s = np.where((t * freqs) % 1.0 < 0.25, 1.0, -1.0) * np.exp(-np.mod(t, 0.09) * 12)
        self._sounds["bonus"] = self._make_sound(0.22 * s)

        self._slash_combos = []
        for idx in range(12):
            base_f = 420.0 * (2.0 ** (idx / 12.0))
            t = np.linspace(0, 0.09, int(sr * 0.09), endpoint=False)
            noise = np.random.uniform(-1, 1, t.shape) * np.exp(-t * 32)
            tone = np.sin(2 * np.pi * (base_f - base_f * 0.35 * t / 0.09) * t) * np.exp(-t * 20)
            self._slash_combos.append(self._make_sound(0.24 * (0.45 * noise + 0.55 * tone)))

    def set_volume(self, master_vol: float):
        self.master_volume = max(0.0, min(1.0, float(master_vol)))
        if not self.enabled:
            return
        for snd in self._sounds.values():
            snd.set_volume(self.master_volume)
        for snd in self._slash_combos:
            snd.set_volume(self.master_volume)

    def play_slash(self, combo: int = 1):
        if not self.enabled or not self._slash_combos or self.master_volume <= 0.01:
            return
        idx = max(0, min(len(self._slash_combos) - 1, combo - 1))
        try:
            self._slash_combos[idx].play()
        except Exception:
            pass

    def play(self, name: str):
        if not self.enabled or self.master_volume <= 0.01:
            return
        snd = self._sounds.get(name)
        if snd is None:
            return
        try:
            snd.play()
        except Exception:
            pass
