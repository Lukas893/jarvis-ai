# ═══════════════════════════════════════════════════════════════════════════════════════════
# J.A.R.V.I.S. OS // DETECTOR ACÚSTICO DE PALMAS DUPLAS CALIBRADO (LOGITECH G733 & WDM/MME)
# Compara o pico impulsivo do bloco contra o piso de ruído adaptativo (EMA) e fator de crista
# no bloco de 100ms para detectar 2 palmas com precisão cirúrgica e zero conflito de stream.
# ═══════════════════════════════════════════════════════════════════════════════════════════

import time
import threading
from typing import Callable, Optional
import numpy as np
import sounddevice as sd


class ClapDetector:
    def __init__(
        self,
        on_clap_callback: Callable[[], None],
        threshold: float = 0.020,
        double_clap: bool = True,
    ):
        self.on_clap_callback = on_clap_callback
        # Limiar mínimo de pico em float32 (-1.0 a 1.0); no G733 o silêncio tem pico ~0.0012
        self.min_peak_threshold = min(max(0.015, threshold), 0.12)
        self.double_clap = double_clap
        self.sample_rate = 16000
        self.block_size = 1600  # 100ms @ 16kHz
        self.is_running = False
        self.noise_floor_rms = 0.0004
        self.last_clap_time = 0.0
        self.last_trigger_time = 0.0
        self.clap_count = 0
        self.spike_armed = True
        self.thread: Optional[threading.Thread] = None

    def process_float_samples(self, audio_float: np.ndarray) -> bool:
        """
        Analisa um bloco de áudio mono em float32 (-1.0 a 1.0).
        """
        if audio_float is None or audio_float.size == 0:
            return False

        current_time = time.time()
        if (current_time - self.last_trigger_time) < 3.0:
            return False

        flat = audio_float.reshape(-1).astype(np.float32)
        max_amplitude = float(np.max(np.abs(flat)))
        rms = float(np.sqrt(np.mean(np.square(flat)))) + 1e-7
        crest_factor = max_amplitude / rms

        dynamic_peak_threshold = max(self.min_peak_threshold, self.noise_floor_rms * 7.0)

        # Atualiza piso de ruído quando o bloco está abaixo do limiar de disparo
        if max_amplitude < dynamic_peak_threshold * 0.65:
            self.noise_floor_rms = 0.92 * self.noise_floor_rms + 0.08 * max(rms, 0.00015)
            self.spike_armed = True

        # Palma real: pico acima do limiar dinâmico E transiente impulsivo no bloco (crest >= 1.65)
        if (
            self.spike_armed
            and max_amplitude >= dynamic_peak_threshold
            and crest_factor >= 1.65
        ):
            self.spike_armed = False
            time_since_last = current_time - self.last_clap_time

            if not self.double_clap:
                self.last_trigger_time = current_time
                self._fire_callback_async()
                return True

            if 0.10 <= time_since_last <= 0.92:
                self.clap_count = 0
                self.last_clap_time = 0.0
                self.last_trigger_time = current_time
                self._fire_callback_async()
                return True
            else:
                self.clap_count = 1
                self.last_clap_time = current_time

        return False

    def feed_int16_block(self, chunk_int16: np.ndarray) -> bool:
        """
        Recebe um bloco int16 (-32768 a 32767) da captura principal de voz (100ms = 1600 amostras)
        e avalia diretamente o transiente impulsivo.
        """
        if chunk_int16 is None or chunk_int16.size == 0:
            return False
        flat_f32 = chunk_int16.reshape(-1).astype(np.float32) / 32768.0
        return self.process_float_samples(flat_f32)

    def _fire_callback_async(self):
        try:
            threading.Thread(target=self.on_clap_callback, daemon=True).start()
        except Exception:
            pass

    def _audio_callback(self, indata, frames, time_info, status):
        if status:
            return
        self.process_float_samples(indata[:, 0])

    def start(self, standalone_stream: bool = False):
        self.is_running = True
        if not standalone_stream:
            return

        def _worker():
            try:
                with sd.InputStream(
                    samplerate=self.sample_rate,
                    blocksize=self.block_size,
                    channels=1,
                    dtype="float32",
                    callback=self._audio_callback,
                ):
                    while self.is_running:
                        sd.sleep(150)
            except Exception:
                pass

        self.thread = threading.Thread(target=_worker, daemon=True)
        self.thread.start()

    def stop(self):
        self.is_running = False
