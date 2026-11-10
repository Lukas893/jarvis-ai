import sys
import os
import re
import shutil
import asyncio
import subprocess

VOICES = [
    "pt-BR-AntonioNeural",
    "pt-BR-FabioNeural",
    "pt-PT-DuarteNeural"
]

JARVIS_PITCH = "-6Hz"
JARVIS_RATE = "+3%"


def format_jarvis_dramatic_pauses(text: str) -> str:
    """
    Aplica cadência dramática de ator (estilo Paul Bettany / Eduardo Borgerth — Homem de Ferro):
    insere micro-respiro antes de vocativos e preserva reticências para inflexão natural.
    """
    t = text.strip()
    if not t:
        return ""
    # Preserva pausas dramáticas nas reticências e travessões
    t = re.sub(r"\.\.\.+", "... ", t)
    t = re.sub(r"\s*[—–]\s*", ", ... ", t)
    # Adiciona leve pausa antes do vocativo se não houver pontuação
    t = re.sub(r"(?<![.,!?;:])\s+(Senhor Lukas\b|senhor\b)", r", \1", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def clean_speech_text(text: str) -> str:
    """Limpa símbolos markdown, divisores e caracteres especiais para síntese vocal natural do Antonio."""
    t = re.sub(r'```[\s\S]*?```', '', text)
    t = re.sub(r'[-=]{3,}', ' ', t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'\1', t)
    t = re.sub(r'\*([^*]+)\*', r'\1', t)
    t = re.sub(r'__([^_]+)__', r'\1', t)
    t = re.sub(r'#+\s*', '', t)
    t = re.sub(r'^\s*[-*•]\s+', '', t, flags=re.MULTILINE)
    t = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', t)
    t = re.sub(r'[\r\n]+', ' ', t)
    t = re.sub(r'\s+', ' ', t)
    return format_jarvis_dramatic_pauses(t)


def apply_mark_vii_helmet_acoustics(mp3_path: str) -> None:
    """
    Aplica o Preset Acústico de Capacete Mark-VII (highpass 85Hz + presença +2.5dB em 3.4kHz + compressor)
    via ffmpeg caso esteja instalado no sistema.
    """
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin or not os.path.exists(mp3_path) or os.path.getsize(mp3_path) < 200:
        return
    tmp_out = mp3_path + ".mk7.mp3"
    try:
        af_chain = (
            "highpass=f=85,"
            "equalizer=f=3400:width_type=q:width=1.4:g=2.5,"
            "acompressor=threshold=-16dB:ratio=2.2:attack=15:release=180"
        )
        res = subprocess.run(
            [ffmpeg_bin, "-y", "-i", mp3_path, "-af", af_chain, "-q:a", "2", tmp_out],
            capture_output=True,
            timeout=6,
            creationflags=(0x08000000 if sys.platform == "win32" else 0)
        )
        if res.returncode == 0 and os.path.exists(tmp_out) and os.path.getsize(tmp_out) > 200:
            os.replace(tmp_out, mp3_path)
        elif os.path.exists(tmp_out):
            os.remove(tmp_out)
    except Exception:
        try:
            if os.path.exists(tmp_out):
                os.remove(tmp_out)
        except Exception:
            pass


async def generate_speech_edge(text: str, output_path: str) -> bool:
    try:
        import edge_tts
    except ImportError:
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "edge-tts"], capture_output=True, timeout=40)
            import edge_tts
        except Exception:
            return False

    # Prioridade absoluta: pt-BR-AntonioNeural com timbre britânico de mordomo cibernético (pitch="-6Hz", rate="+3%")
    for voice in VOICES:
        try:
            communicate = edge_tts.Communicate(text, voice=voice, pitch=JARVIS_PITCH, rate=JARVIS_RATE)
            await communicate.save(output_path)
            if os.path.exists(output_path) and os.path.getsize(output_path) > 100:
                apply_mark_vii_helmet_acoustics(output_path)
                return True
        except Exception:
            try:
                communicate = edge_tts.Communicate(text, voice=voice)
                await communicate.save(output_path)
                if os.path.exists(output_path) and os.path.getsize(output_path) > 100:
                    apply_mark_vii_helmet_acoustics(output_path)
                    return True
            except Exception:
                continue

    # Se falhar, tenta auto-atualização do edge-tts uma única vez
    try:
        res = subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "edge-tts"], capture_output=True, timeout=45)
        if res.returncode == 0:
            import importlib
            import edge_tts
            importlib.reload(edge_tts)
            communicate = edge_tts.Communicate(text, voice="pt-BR-AntonioNeural", pitch=JARVIS_PITCH, rate=JARVIS_RATE)
            await communicate.save(output_path)
            if os.path.exists(output_path) and os.path.getsize(output_path) > 100:
                apply_mark_vii_helmet_acoustics(output_path)
                return True
    except Exception:
        pass

    return False


def main():
    if len(sys.argv) < 3:
        print("Uso: python edge_tts_voice.py <texto> <arquivo_saida> OU python edge_tts_voice.py --file <arquivo_texto> <arquivo_saida>")
        sys.exit(1)

    if sys.argv[1] == "--file":
        text_file_path = sys.argv[2]
        output_path = sys.argv[3]
        with open(text_file_path, "r", encoding="utf-8") as f:
            raw_text = f.read()
    else:
        raw_text = sys.argv[1]
        output_path = sys.argv[2]

    text = clean_speech_text(raw_text)
    if not text:
        sys.exit(1)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    # Usa exclusivamente Edge-TTS Neural (pt-BR-AntonioNeural), sem cair no SAPI robótico do Windows
    try:
        ok = asyncio.run(generate_speech_edge(text, output_path))
        if ok:
            print(f"OK:{output_path}")
            return
    except Exception as e:
        print(f"[Aviso] Edge-TTS falhou ({e}).", file=sys.stderr)

    sys.exit(1)


if __name__ == "__main__":
    main()
