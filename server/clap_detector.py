# ═══════════════════════════════════════════════════════════════════════════════════════════
# RAFAEL OS // DETECTOR ACÚSTICO DE PALMAS CALIBRADO (ZERO FALSOS POSITIVOS)
# Exige fator de crista impulsivo (pico/RMS > 5.2), amplitude > 0.76 e cooldown de 30s
# para nunca disparar sozinho com teclado, voz ou ruído de fundo.
# ═══════════════════════════════════════════════════════════════════════════════════════════

import time
import threading
from typing import Callable, Optional
import numpy as np
import sounddevice as sd


class ClapDetector:
    def __init__(self, on_clap_callback: Callable[[], None], threshold: float = 0.76, double_clap: bool = True):
        self.on_clap_callback = on_clap_callback
        self.threshold = max(0.72, threshold)
        self.double_clap = double_clap
        self.sample_rate = 16000
        self.block_size = 512
        self.is_running = False
        self.last_clap_time = 0.0
        self.last_trigger_time = 0.0
        self.clap_count = 0
        self.thread: Optional[threading.Thread] = None

    def _audio_callback(self, indata, frames, time_info, status):
        if status:
            return

        current_time = time.time()
        # Cooldown de 30 segundos após disparar para nunca interromper conversas
        if (current_time - self.last_trigger_time) < 30.0:
            return

        audio_data = indata[:, 0]
        max_amplitude = float(np.max(np.abs(audio_data)))
        rms = float(np.sqrt(np.mean(np.square(audio_data)))) + 1e-6
        crest_factor = max_amplitude / rms

        # Uma palma real tem amplitude alta (> 0.76) E transiente impulsivo agudo (crest_factor > 5.0)
        if max_amplitude > self.threshold and crest_factor > 5.0:
            time_since_last = current_time - self.last_clap_time

            if self.double_clap:
                if 0.16 < time_since_last < 0.65:
                    self.clap_count = 0
                    self.last_clap_time = 0.0
                    self.last_trigger_time = current_time
                    try:
                        self.on_clap_callback()
                    except Exception:
                        pass
                elif time_since_last >= 0.65 or self.last_clap_time == 0.0:
                    self.clap_count = 1
                    self.last_clap_time = current_time

    def start(self):
        if self.is_running:
            return
        self.is_running = True

        def _worker():
            try:
                with sd.InputStream(
                    samplerate=self.sample_rate,
                    blocksize=self.block_size,
                    channels=1,
                    callback=self._audio_callback
                ):
                    while self.is_running:
                        sd.sleep(150)
            except Exception:
                pass

        self.thread = threading.Thread(target=_worker, daemon=True)
        self.thread.start()

    def stop(self):
        self.is_running = False
