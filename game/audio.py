"""Procedural synthesized sound effects using NumPy (or stdlib math fallback) and Pygame mixer."""

from array import array
import math
import random
from typing import Dict, List, Optional, Sequence, Union

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

import pygame


class SoundManager:
    """Generates and plays crisp tactical sound effects without external audio assets."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.muted = False
        self.master_volume = 0.8
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self._sample_rate = 22050
        self._initialized = False

        if self.enabled:
            self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=self._sample_rate, size=-16, channels=1, buffer=512)
            self._build_sounds()
            self._initialized = True
        except Exception:
            # Headless environments or systems without audio devices fall back silently.
            self._initialized = False

    def _to_sound(self, wave: Union[Sequence[float], "np.ndarray"]) -> pygame.mixer.Sound:
        if np is not None and isinstance(wave, np.ndarray):
            clipped = np.clip(wave, -1.0, 1.0)
            pcm = (clipped * 32767).astype(np.int16)
            return pygame.mixer.Sound(buffer=pcm.tobytes())
        pcm_arr = array("h", (int(max(-1.0, min(1.0, s)) * 32767) for s in wave))
        return pygame.mixer.Sound(buffer=pcm_arr.tobytes())

    def _build_sounds(self) -> None:
        if np is None:
            self._build_sounds_stdlib()
            return
        sr = self._sample_rate
        rng = np.random.default_rng(42)

        def noise_burst(dur: float, decay: float, freq: float = 0.0) -> np.ndarray:
            n = int(sr * dur)
            t = np.linspace(0.0, dur, n, endpoint=False)
            env = np.exp(-t * decay)
            sig = rng.uniform(-1.0, 1.0, n) * 0.65
            if freq > 0:
                sig += np.sin(2.0 * np.pi * freq * np.exp(-t * 14.0) * t) * 0.45
            return sig * env

        # Weapons
        self.sounds["shoot:pistol"] = self._to_sound(noise_burst(0.11, 32.0, 260.0) * 0.45)
        self.sounds["shoot:deagle"] = self._to_sound(noise_burst(0.16, 20.0, 190.0) * 0.56)
        self.sounds["shoot:m4"] = self._to_sound(noise_burst(0.08, 38.0, 240.0) * 0.40)
        self.sounds["shoot:rifle"] = self._to_sound(noise_burst(0.09, 36.0, 210.0) * 0.40)
        self.sounds["shoot:smg"] = self._to_sound(noise_burst(0.07, 45.0, 320.0) * 0.34)
        self.sounds["shoot:shotgun"] = self._to_sound(noise_burst(0.24, 15.0, 130.0) * 0.60)
        self.sounds["shoot:sniper"] = self._to_sound(noise_burst(0.28, 13.0, 420.0) * 0.60)

        # Melee slash & grenade toss
        t_mel = np.linspace(0.0, 0.14, int(sr * 0.14), endpoint=False)
        mel_wave = (
            rng.uniform(-1.0, 1.0, len(t_mel)) * 0.45
            + np.sin(2.0 * np.pi * (420.0 + t_mel * 2200.0) * t_mel) * 0.35
        ) * np.exp(-t_mel * 18.0)
        self.sounds["melee"] = self._to_sound(mel_wave * 0.55)

        t_thr = np.linspace(0.0, 0.11, int(sr * 0.11), endpoint=False)
        self.sounds["throw"] = self._to_sound(
            np.sin(2.0 * np.pi * (320.0 - t_thr * 1100.0) * t_thr) * np.exp(-t_thr * 22.0) * 0.32
        )

        # Explosion
        n_exp = int(sr * 0.48)
        t_exp = np.linspace(0.0, 0.48, n_exp, endpoint=False)
        exp_wave = (
            rng.uniform(-1.0, 1.0, n_exp) * 0.6
            + np.sin(2.0 * np.pi * 65.0 * t_exp * np.exp(-t_exp * 3.0)) * 0.5
        ) * np.exp(-t_exp * 6.5)
        self.sounds["explosion"] = self._to_sound(exp_wave * 0.65)

        # Hit / Kill / Jump / Reload / Pickup / UI
        t_hit = np.linspace(0.0, 0.07, int(sr * 0.07), endpoint=False)
        self.sounds["hit"] = self._to_sound(
            np.sin(2.0 * np.pi * 920.0 * t_hit) * np.exp(-t_hit * 45.0) * 0.35
        )

        t_kill = np.linspace(0.0, 0.22, int(sr * 0.22), endpoint=False)
        freq_k = np.where(t_kill < 0.1, 660.0, 990.0)
        self.sounds["kill"] = self._to_sound(
            np.sin(2.0 * np.pi * freq_k * t_kill) * np.exp(-t_kill * 10.0) * 0.4
        )

        t_jump = np.linspace(0.0, 0.12, int(sr * 0.12), endpoint=False)
        self.sounds["jump"] = self._to_sound(
            np.sin(2.0 * np.pi * (180.0 + t_jump * 1600.0) * t_jump) * np.exp(-t_jump * 18.0) * 0.3
        )

        t_rel = np.linspace(0.0, 0.14, int(sr * 0.14), endpoint=False)
        self.sounds["reload"] = self._to_sound(
            np.sin(2.0 * np.pi * 520.0 * t_rel) * np.exp(-t_rel * 24.0) * 0.28
        )

        t_pick = np.linspace(0.0, 0.18, int(sr * 0.18), endpoint=False)
        freq_p = np.where(t_pick < 0.08, 523.0, 784.0)
        self.sounds["pickup"] = self._to_sound(
            np.sin(2.0 * np.pi * freq_p * t_pick) * np.exp(-t_pick * 12.0) * 0.35
        )

        t_ui = np.linspace(0.0, 0.04, int(sr * 0.04), endpoint=False)
        self.sounds["ui"] = self._to_sound(
            np.sin(2.0 * np.pi * 740.0 * t_ui) * np.exp(-t_ui * 65.0) * 0.22
        )

    def _build_sounds_stdlib(self) -> None:
        sr = self._sample_rate
        rng = random.Random(42)

        def noise_burst(dur: float, decay: float, freq: float = 0.0, amp: float = 1.0) -> List[float]:
            n = int(sr * dur)
            out: List[float] = []
            for i in range(n):
                t = i / sr
                env = math.exp(-t * decay)
                sig = rng.uniform(-1.0, 1.0) * 0.65
                if freq > 0.0:
                    sig += math.sin(2.0 * math.pi * freq * math.exp(-t * 14.0) * t) * 0.45
                out.append(sig * env * amp)
            return out

        self.sounds["shoot:pistol"] = self._to_sound(noise_burst(0.11, 32.0, 260.0, 0.45))
        self.sounds["shoot:deagle"] = self._to_sound(noise_burst(0.16, 20.0, 190.0, 0.56))
        self.sounds["shoot:m4"] = self._to_sound(noise_burst(0.08, 38.0, 240.0, 0.40))
        self.sounds["shoot:rifle"] = self._to_sound(noise_burst(0.09, 36.0, 210.0, 0.40))
        self.sounds["shoot:smg"] = self._to_sound(noise_burst(0.07, 45.0, 320.0, 0.34))
        self.sounds["shoot:shotgun"] = self._to_sound(noise_burst(0.24, 15.0, 130.0, 0.60))
        self.sounds["shoot:sniper"] = self._to_sound(noise_burst(0.28, 13.0, 420.0, 0.60))

        self.sounds["melee"] = self._to_sound([
            (rng.uniform(-1.0, 1.0) * 0.45 + math.sin(2.0 * math.pi * (420.0 + (i / sr) * 2200.0) * (i / sr)) * 0.35)
            * math.exp(-(i / sr) * 18.0) * 0.55
            for i in range(int(sr * 0.14))
        ])
        self.sounds["throw"] = self._to_sound([
            math.sin(2.0 * math.pi * (320.0 - (i / sr) * 1100.0) * (i / sr)) * math.exp(-(i / sr) * 22.0) * 0.32
            for i in range(int(sr * 0.11))
        ])
        self.sounds["explosion"] = self._to_sound([
            (rng.uniform(-1.0, 1.0) * 0.6 + math.sin(2.0 * math.pi * 65.0 * (i / sr) * math.exp(-(i / sr) * 3.0)) * 0.5)
            * math.exp(-(i / sr) * 6.5) * 0.65
            for i in range(int(sr * 0.48))
        ])
        self.sounds["hit"] = self._to_sound([
            math.sin(2.0 * math.pi * 920.0 * (i / sr)) * math.exp(-(i / sr) * 45.0) * 0.35
            for i in range(int(sr * 0.07))
        ])
        self.sounds["kill"] = self._to_sound([
            math.sin(2.0 * math.pi * (660.0 if (i / sr) < 0.1 else 990.0) * (i / sr)) * math.exp(-(i / sr) * 10.0) * 0.4
            for i in range(int(sr * 0.22))
        ])
        self.sounds["jump"] = self._to_sound([
            math.sin(2.0 * math.pi * (180.0 + (i / sr) * 1600.0) * (i / sr)) * math.exp(-(i / sr) * 18.0) * 0.3
            for i in range(int(sr * 0.12))
        ])
        self.sounds["reload"] = self._to_sound([
            math.sin(2.0 * math.pi * 520.0 * (i / sr)) * math.exp(-(i / sr) * 24.0) * 0.28
            for i in range(int(sr * 0.14))
        ])
        self.sounds["pickup"] = self._to_sound([
            math.sin(2.0 * math.pi * (523.0 if (i / sr) < 0.08 else 784.0) * (i / sr)) * math.exp(-(i / sr) * 12.0) * 0.35
            for i in range(int(sr * 0.18))
        ])
        self.sounds["ui"] = self._to_sound([
            math.sin(2.0 * math.pi * 740.0 * (i / sr)) * math.exp(-(i / sr) * 65.0) * 0.22
            for i in range(int(sr * 0.04))
        ])

    def play(self, key: str, volume: float = 0.75) -> None:
        if not self._initialized or self.muted:
            return
        snd: Optional[pygame.mixer.Sound] = self.sounds.get(key)
        if snd is not None:
            snd.set_volume(max(0.0, min(1.0, volume * self.master_volume)))
            snd.play()

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted

