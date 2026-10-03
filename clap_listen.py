#!/usr/bin/env python3
"""Desktop Jarvis:

1. Detecta palmas duplas no microfone.
2. Abre Spotify, Chrome (Claude / Binance) e Cursor.
3. Dá as boas-vindas pelo Edge-TTS.
4. Escuta seu comando de voz -> Transcreve via Groq Whisper large-v3-turbo ->
Responde com IA via Edge-TTS.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave
import webbrowser

from dotenv import load_dotenv
import edge_tts
from groq import Groq
import numpy as np
import sounddevice as sd
import soundfile as sf

load_dotenv(Path(__file__).resolve().parent / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("jarvis_system")

# --- Parâmetros de Áudio e Detecção de Palmas ---
SAMPLE_RATE = 44100
BLOCK_MS = 40
CHANNELS = 1

SPIKE_RATIO = 7.0
COOLDOWN_S = 0.45
MIN_DOUBLE_GAP_S = 0.10
MAX_DOUBLE_GAP_S = 0.86
RETRIGGER_RATIO = 0.55
NOISE_FLOOR_ALPHA = 0.992
MIN_RMS = 0.008
QUIET_GATE_MULT = 2.2
INPUT_PROBE_S = 0.5
INPUT_SILENT_RMS = 0.001

# --- Ações de Aplicativos ---
SONG_URI = (
    "https://open.spotify.com/track/39shmbIHICJ2Wxnk1fPSdz?si=2900c75c2e2d4b82"
)
FOCUS_EXISTING_CURSOR_ON_DOUBLE_CLAP = True
CURSOR_OPEN_FULLSCREEN = True
OPEN_CLAUDE_CODE_IN_CHROME = True
OPEN_BINANCE_BTC_IN_CHROME = True
OPEN_CHROME_FULLSCREEN = True
CHROME_SEPARATE_SITE_PROFILES = False
CLAUDE_CHROME_MONITOR = 1
BINANCE_CHROME_MONITOR = 3

# --- Configuração de Voz do Jarvis (Edge-TTS) ---
JARVIS_VOICE = "pt-BR-AntonioNeural"
JARVIS_RATE = "-4%"
JARVIS_PITCH = "-3Hz"
JARVIS_WELCOME_PHRASE = (
    "Bem-vindo de volta, senhor. Todos os terminais e monitores foram"
    " posicionados. Como posso ajudá-lo agora?"
)


def block_samples() -> int:
  return max(int(SAMPLE_RATE * BLOCK_MS / 1000), 1)


def rms_mono(block: np.ndarray) -> float:
  if block.ndim > 1:
    block = np.mean(block.astype(np.float64), axis=1)
  else:
    block = block.astype(np.float64)
  if block.size == 0:
    return 0.0
  return float(np.sqrt(np.mean(block**2)))


def _choose_input_device(blocksize: int) -> int:
  default = sd.default.device[0]
  return default if (default is not None and default >= 0) else 0


# --- Síntese de Voz (TTS) ---
async def _async_falar(text: str):
  comunicador = edge_tts.Communicate(
      text=text, voice=JARVIS_VOICE, rate=JARVIS_RATE, pitch=JARVIS_PITCH
  )
  buffer_bytes = bytearray()
  async for chunk in comunicador.stream():
    if chunk["type"] == "audio":
      buffer_bytes.extend(chunk["data"])

  audio_stream = io.BytesIO(buffer_bytes)
  data, samplerate = sf.read(audio_stream, dtype="float32")
  sd.play(data, samplerate)
  sd.wait()


def falar(text: str) -> None:
  """Executa a síntese de voz de forma síncrona."""
  try:
    asyncio.run(_async_falar(text))
  except Exception as e:
    log.warning("Erro ao falar: %s", e)


# --- Captura de Voz e STT (Groq Whisper large-v3-turbo) ---
def gravar_comando_usuario(
    silence_timeout_s: float = 1.5, max_seconds: float = 12.0
) -> bytes | None:
  """Grava áudio do microfone até detectar silêncio após o início da fala."""
  log.info("🎤 [Jarvis]: Ouvindo seu comando... (Pode falar)")
  blocksize = block_samples()
  collected_frames = []

  started_speaking = False
  silence_start = None
  deadline = time.monotonic() + max_seconds
  threshold = 0.015

  with sd.InputStream(
      samplerate=SAMPLE_RATE,
      channels=CHANNELS,
      dtype="int16",
      blocksize=blocksize,
  ) as stream:
    while time.monotonic() < deadline:
      data, _ = stream.read(blocksize)
      level = rms_mono(data) / 32768.0

      if level > threshold:
        if not started_speaking:
          started_speaking = True
          log.info("Fala detectada...")
        silence_start = None
        collected_frames.append(data.tobytes())
      elif started_speaking:
        collected_frames.append(data.tobytes())
        if silence_start is None:
          silence_start = time.monotonic()
        elif time.monotonic() - silence_start >= silence_timeout_s:
          log.info("Silêncio detectado. Processando...")
          break

  if not collected_frames or not started_speaking:
    log.info("Nenhuma fala detectada.")
    return None

  raw_bytes = b"".join(collected_frames)
  wav_io = io.BytesIO()
  with wave.open(wav_io, "wb") as wf:
    wf.setnchannels(CHANNELS)
    wf.setsampwidth(2)
    wf.setframerate(SAMPLE_RATE)
    wf.writeframes(raw_bytes)
  wav_io.seek(0)
  wav_io.name = "audio.wav"
  return wav_io.read()


def processar_comando_groq(audio_wav_bytes: bytes) -> None:
  """Envia para Groq Whisper large-v3-turbo e responde com a IA."""
  api_key = os.environ.get("GROQ_API_KEY", "").strip()
  if not api_key:
    log.error("GROQ_API_KEY não encontrada no .env!")
    falar("Senhor, a chave de acesso da Groq não foi configurada.")
    return

  try:
    client = Groq(api_key=api_key)

    # 1. Transcrição Ultra-Rápida com Whisper large-v3-turbo
    log.info("Transcrevendo com Whisper large-v3-turbo...")
    audio_file = io.BytesIO(audio_wav_bytes)
    audio_file.name = "audio.wav"

    transcription = client.audio.transcriptions.create(
        file=audio_file,
        model="whisper-large-v3-turbo",
        language="pt",
        response_format="text",
    )
    texto_usuario = str(transcription).strip()
    log.info("Você disse: %s", texto_usuario)

    if not texto_usuario:
      return

    # 2. Resposta Rápida com LLM via Groq (Llama-3.3-70b)
    log.info("Consultando cérebro do Jarvis...")
    resposta_ia = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {
                "role": "system",
                "content": (
                    "Você é o J.A.R.V.I.S., o assistente de inteligência"
                    " artificial de alta tecnologia. Responda de forma concisa,"
                    " altamente educada, formal e eficiente em português do"
                    " Brasil, sempre chamando o usuário de 'senhor'."
                ),
            },
            {"role": "user", "content": texto_usuario},
        ],
        max_tokens=250,
        temperature=0.6,
    )

    resposta_texto = resposta_ia.choices[0].message.content.strip()
    log.info("Jarvis: %s", resposta_texto)

    # 3. Resposta falada via Edge-TTS
    falar(resposta_texto)

  except Exception as e:
    log.error("Erro na comunicação com a Groq: %s", e)
    falar("Desculpe senhor, ocorreu uma interferência no canal de comunicação.")


# --- Ações de Janelas e Programas ---
def play_song(uri: str) -> None:
  if not uri.strip():
    return
  try:
    if sys.platform == "win32":
      os.startfile(uri.strip())
    else:
      webbrowser.open(uri.strip())
  except OSError as e:
    log.warning("Could not open SONG_URI: %s", e)


def _chrome_executable() -> str | None:
  if sys.platform == "win32":
    for base in (
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        os.environ.get("LOCALAPPDATA", ""),
    ):
      if not base:
        continue
      p = os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")
      if os.path.isfile(p):
        return p
  return shutil.which("google-chrome") or shutil.which("chrome")


def _open_url_in_chrome(url: str) -> None:
  chrome = _chrome_executable()
  if chrome:
    subprocess.Popen(
        [chrome, "--new-window", url.strip()],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
  else:
    webbrowser.open(url.strip())


def open_cursor_window() -> None:
  local = os.environ.get("LOCALAPPDATA", "")
  exe = (
      os.path.join(local, "Programs", "cursor", "Cursor.exe")
      if local
      else shutil.which("cursor")
  )
  if exe and os.path.isfile(exe):
    subprocess.Popen(
        [exe],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def run_double_clap_routine() -> None:
    """Executa a sequência completa de despertar do Jarvis."""
    log.info("⚡ [Jarvis]: Dupla palma detectada! Inicializando ambiente...")

    # 1. Abre seus programas favoritos
    play_song(SONG_URI)
    if OPEN_CLAUDE_CODE_IN_CHROME:
        _open_url_in_chrome(os.environ.get("CLAUDE_CODE_URL") or "https://claude.ai/new")
    if OPEN_BINANCE_BTC_IN_CHROME:
        _open_url_in_chrome(os.environ.get("BINANCE_BTC_URL") or "https://www.binance.com/en/trade/BTC_USDT")
    open_cursor_window()

    # 2. Abre a tela do HUD do Jarvis com o Cérebro 3D no navegador
    _open_url_in_chrome("http://localhost:8000")

    # 3. Puxa o Briefing Completo (Clima ao vivo de Anápolis + Notícias reais de Tecnologia)
    texto_relatorio = JARVIS_WELCOME_PHRASE
    try:
        # Consulta o endpoint de briefing do seu run_hud.py
        import httpx
        with httpx.Client(timeout=6.0) as client:
            res = client.get("http://localhost:8000/api/briefing")
            if res.status_code == 200:
                dados = res.json()
                texto_relatorio = dados.get("text", JARVIS_WELCOME_PHRASE)
    except Exception as e:
        log.warning("Servidor HUD local não respondeu, usando frase padrão: %s", e)

    # 4. Fala o relatório completo com voz grave via Edge-TTS
    time.sleep(1.0)
    falar(texto_relatorio)

    # 5. Abre o microfone para ouvir suas ordens
    audio_bytes = gravar_comando_usuario()
    if audio_bytes:
        processar_comando_groq(audio_bytes)

# --- Loop Principal do Microfone (Palmas) ---
def main() -> int:
  blocksize = block_samples()
  noise_floor = 1e-4
  last_logged_double = 0.0
  first_clap_time: float | None = None
  spike_armed = True
  routine_done = False

  log.info("Jarvis aguardando palmas duplas no microfone...")
  input_idx = _choose_input_device(blocksize)

  try:
    with sd.InputStream(
        device=input_idx,
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype="float32",
        blocksize=blocksize,
    ) as stream:
      while True:
        data, _ = stream.read(blocksize)
        level = rms_mono(data)

        if level < noise_floor * QUIET_GATE_MULT:
          noise_floor = NOISE_FLOOR_ALPHA * noise_floor + (
              1.0 - NOISE_FLOOR_ALPHA
          ) * max(level, 1e-7)

        threshold = max(noise_floor * SPIKE_RATIO, MIN_RMS)
        now = time.monotonic()

        if level < threshold * RETRIGGER_RATIO:
          spike_armed = True

        if (
            spike_armed
            and level >= threshold
            and (now - last_logged_double) >= COOLDOWN_S
        ):
          spike_armed = False
          if first_clap_time is None:
            first_clap_time = now
            log.info("👏 1ª palma detectada! Bata a segunda...")
          else:
            gap = now - first_clap_time
            if MIN_DOUBLE_GAP_S <= gap <= MAX_DOUBLE_GAP_S:
              first_clap_time = None
              last_logged_double = now
              if not routine_done:
                routine_done = True
                log.info("Palmas duplas detectadas!")
                threading.Thread(
                    target=run_double_clap_routine, daemon=True
                ).start()
            else:
              first_clap_time = now

  except KeyboardInterrupt:
    log.info("Jarvis encerrado.")
    return 0
  except sd.PortAudioError as e:
    log.error("Erro de áudio: %s", e)
    return 1
  return 0


if __name__ == "__main__":
  sys.exit(main())