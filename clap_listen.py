#!/usr/bin/env python3
"""
Desktop Rafael AI OS / Jarvis Sentinel:
1. Detecta palmas duplas no microfone em segundo plano (baixa CPU).
2. Abre Spotify e Cursor nativamente.
3. Inicializa as duas telas frameless do Rafael (Display 1 + Display 2).
4. Dá as boas-vindas pelo Edge-TTS com voz neural grave.
5. Escuta seu comando de voz -> Transcreve via Groq Whisper large-v3-turbo -> Responde via IA.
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

# Carrega as variáveis de ambiente (.env da pasta atual ou da pasta pai)
env_path = Path(__file__).resolve().parent / ".env"
if not env_path.exists():
    env_path = Path(__file__).resolve().parent.parent / "rafael-system" / ".env"
load_dotenv(env_path)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("rafael_sentinel")

# =====================================================================
# 1. PARÂMETROS ACÚSTICOS E DETECÇÃO DE PALMAS DUPLAS
# =====================================================================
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

# =====================================================================
# 2. CONFIGURAÇÕES DE APLICATIVOS E TELAS
# =====================================================================
# Spotify
OPEN_SPOTIFY_ON_DOUBLE_CLAP = True
SONG_URI = (
    "https://open.spotify.com/track/39shmbIHICJ2Wxnk1fPSdz?si=2900c75c2e2d4b82"
)

# Cursor Editor
OPEN_CURSOR_ON_DOUBLE_CLAP = True
FOCUS_EXISTING_CURSOR_ON_DOUBLE_CLAP = True
CURSOR_OPEN_FULLSCREEN = True

# Navegadores Google / Abas (DESATIVADOS - sistema 100% nativo sem janelas web)
OPEN_CLAUDE_CODE_IN_CHROME = False
OPEN_BINANCE_BTC_IN_CHROME = False
OPEN_CHROME_FULLSCREEN = False
CHROME_SEPARATE_SITE_PROFILES = False
CLAUDE_CHROME_MONITOR = 1
BINANCE_CHROME_MONITOR = 3

# Inicialização Nativa do Rafael (Dual-Display Frameless)
OPEN_RAFAEL_NATIVE = True

# =====================================================================
# 3. SÍNTESE DE VOZ NEURAL (EDGE-TTS)
# =====================================================================
JARVIS_VOICE = "pt-BR-AntonioNeural"
JARVIS_RATE = "-4%"
JARVIS_PITCH = "-3Hz"
JARVIS_WELCOME_PHRASE = (
    "Bem-vindo de volta, senhor. Todos os monitores e núcleos do Rafael foram posicionados. "
    "Como posso ajudá-lo agora?"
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
        log.warning("Erro ao sintetizar voz: %s", e)

# =====================================================================
# 4. CAPTURA DE VOZ E TRANSCRIÇÃO (GROQ WHISPER)
# =====================================================================
def gravar_comando_usuario(
    silence_timeout_s: float = 1.5, max_seconds: float = 12.0
) -> bytes | None:
    """Grava o áudio do microfone até detectar silêncio após o início da fala."""
    log.info("🎤 [Rafael]: Ouvindo seu comando... (Pode falar)")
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
                    log.info("Voz detectada no microfone...")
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
    """Transcreve com Whisper large-v3-turbo e processa com a inteligência do Rafael."""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        log.error("GROQ_API_KEY não encontrada no .env!")
        falar("Senhor, a chave de acesso da Groq não foi configurada no arquivo de ambiente.")
        return

    try:
        client = Groq(api_key=api_key)

        # 1. Transcrição Ultra-Rápida
        log.info("Transcrevendo com Groq Whisper large-v3-turbo...")
        audio_file = io.BytesIO(audio_wav_bytes)
        audio_file.name = "audio.wav"

        transcription = client.audio.transcriptions.create(
            file=audio_file,
            model="whisper-large-v3-turbo",
            language="pt",
            response_format="text",
        )
        texto_usuario = str(transcription).strip()
        log.info("Comando reconhecido: '%s'", texto_usuario)

        if not texto_usuario:
            return

        # 2. Raciocínio com IA (Llama-3.3-70b / Nemotron)
        log.info("Consultando o núcleo de inteligência do Rafael...")
        prompt_sistema = (
            "Você é RAFAEL: o cérebro central de inteligência autônoma e comando operacional "
            "(a fusão definitiva entre J.A.R.V.I.S. e Ultron, inspirado no Rei da Sabedoria). "
            "Responda de forma concisa, calculista, sofisticada e altamente respeitosa em português do Brasil, "
            "sempre chamando o usuário de 'senhor' e sem rodeios."
        )

        resposta_ia = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": prompt_sistema},
                {"role": "user", "content": texto_usuario},
            ],
            max_tokens=250,
            temperature=0.6,
        )

        resposta_texto = resposta_ia.choices[0].message.content.strip()
        log.info("Rafael: %s", resposta_texto)

        # 3. Resposta em áudio pelo Edge-TTS
        falar(resposta_texto)

    except Exception as e:
        log.error("Erro no processamento com a IA: %s", e)
        falar("Desculpe senhor, ocorreu uma interferência no canal de comunicação.")

# =====================================================================
# 5. EXECUÇÃO DE APLICATIVOS (SPOTIFY, CURSOR E RAFAEL NATIVO)
# =====================================================================
def play_song(uri: str) -> None:
    """Abre o Spotify e toca a música configurada."""
    if not uri.strip():
        return
    try:
        log.info("Inicializando Spotify...")
        if sys.platform == "win32":
            os.startfile(uri.strip())
        else:
            webbrowser.open(uri.strip())
    except OSError as e:
        log.warning("Não foi possível iniciar o Spotify: %s", e)

def open_cursor_window() -> None:
    """Abre o Cursor Editor."""
    local = os.environ.get("LOCALAPPDATA", "")
    exe = (
        os.path.join(local, "Programs", "cursor", "Cursor.exe")
        if local
        else shutil.which("cursor")
    )
    if exe and os.path.isfile(exe):
        log.info("Iniciando Cursor...")
        subprocess.Popen(
            [exe],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

def open_rafael_system() -> None:
    """Abre as duas telas nativas do Rafael via Electron (Sem janelas do Google)."""
    base_dir = Path(__file__).resolve().parent
    
    # Procura o lançador silencioso .vbs
    vbs_candidates = [
        base_dir / "iniciar_silencioso.vbs",
        base_dir.parent / "rafael-system" / "iniciar_silencioso.vbs",
        base_dir / "rafael-system" / "iniciar_silencioso.vbs",
    ]
    
    vbs_path = None
    for p in vbs_candidates:
        if p.exists():
            vbs_path = p
            break

    if vbs_path:
        log.info("🚀 [Rafael]: Lançando displays nativos em tela cheia via %s...", vbs_path.name)
        subprocess.Popen(["wscript.exe", str(vbs_path)], shell=False)
    else:
        # Fallback direto: executa npm run app dentro da pasta do rafael-system
        rafael_dir = base_dir if (base_dir / "package.json").exists() else (base_dir.parent / "rafael-system")
        if rafael_dir.exists():
            log.info("🚀 [Rafael]: Lançando displays nativos via npm run app...")
            subprocess.Popen(
                "npm run app",
                cwd=str(rafael_dir),
                shell=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            log.error("Diretório do rafael-system não localizado.")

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

# =====================================================================
# 6. ROTINA COMPLETA DE DESPERTAR POR PALMAS DUPLAS
# =====================================================================
def run_double_clap_routine() -> None:
    """Executa a sequência de despertar cinematográfica com 2 palmas."""
    log.info("⚡ [Rafael]: Dupla palma detectada! Inicializando ambiente completo...")

    # 1. Abre o Spotify e toca a música
    if OPEN_SPOTIFY_ON_DOUBLE_CLAP:
        play_song(SONG_URI)

    # 2. Abre o Cursor Editor
    if OPEN_CURSOR_ON_DOUBLE_CLAP:
        open_cursor_window()

    # 3. Abre as duas telas nativas do Rafael (Sem Google Chrome)
    if OPEN_RAFAEL_NATIVE:
        open_rafael_system()

    # 4. Consulta o Briefing do Servidor Local (porta 8080 ou 8000)
    texto_relatorio = JARVIS_WELCOME_PHRASE
    try:
        import httpx
        with httpx.Client(timeout=4.0) as client:
            # Tenta a porta padrão do novo Rafael (8080)
            res = None
            for port in [8080, 8000]:
                try:
                    res = client.get(f"http://localhost:{port}/api/briefing")
                    if res.status_code == 200:
                        break
                except Exception:
                    continue
            if res and res.status_code == 200:
                dados = res.json()
                texto_relatorio = dados.get("text", JARVIS_WELCOME_PHRASE)
    except Exception as e:
        log.warning("Servidor de telemetria não respondeu com briefing dinâmico: %s", e)

    # 5. Fala as boas-vindas com voz grave via Edge-TTS
    time.sleep(1.2)
    falar(texto_relatorio)

    # 6. Abre o microfone para ouvir suas ordens
    audio_bytes = gravar_comando_usuario()
    if audio_bytes:
        processar_comando_groq(audio_bytes)

# =====================================================================
# 7. LOOP PRINCIPAL DO SENTINELA (ESCUTA CONTÍNUA DE PALMAS)
# =====================================================================
def main() -> int:
    blocksize = block_samples()
    noise_floor = 1e-4
    last_logged_double = 0.0
    first_clap_time: float | None = None
    spike_armed = True
    routine_running = False

    log.info("═══════════════════════════════════════════════════════")
    log.info("  SENTINELA RAFAEL ONLINE // AGUARDANDO 2 PALMAS (👏 👏)")
    log.info("═══════════════════════════════════════════════════════")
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

                # Ajuste contínuo de piso de ruído acústico
                if level < noise_floor * QUIET_GATE_MULT:
                    noise_floor = NOISE_FLOOR_ALPHA * noise_floor + (
                        1.0 - NOISE_FLOOR_ALPHA
                    ) * max(level, 1e-7)

                threshold = max(noise_floor * SPIKE_RATIO, MIN_RMS)
                now = time.monotonic()

                if level < threshold * RETRIGGER_RATIO:
                    spike_armed = True

                # Disparo na detecção do pico acústico
                if (
                    spike_armed
                    and level >= threshold
                    and (now - last_logged_double) >= COOLDOWN_S
                ):
                    spike_armed = False
                    if first_clap_time is None:
                        first_clap_time = now
                        log.info("👏 1ª palma detectada! Aguardando segunda palma...")
                    else:
                        gap = now - first_clap_time
                        if MIN_DOUBLE_GAP_S <= gap <= MAX_DOUBLE_GAP_S:
                            first_clap_time = None
                            last_logged_double = now
                            log.info("👏 👏 Dupla palma confirmada! Disparando Rafael...")
                            
                            # Dispara a rotina em thread separada para não travar o loop de áudio
                            threading.Thread(
                                target=run_double_clap_routine, daemon=True
                            ).start()
                        else:
                            first_clap_time = now

    except KeyboardInterrupt:
        log.info("Sentinela Rafael encerrado pelo usuário.")
        return 0
    except sd.PortAudioError as e:
        log.error("Erro no subsistema de áudio PortAudio: %s", e)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())