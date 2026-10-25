import sys
import os
import re
import asyncio
import subprocess

VOICES = [
    "pt-BR-AntonioNeural",
    "pt-BR-FabioNeural",
    "pt-PT-DuarteNeural"
]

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
    return t.strip()

async def generate_speech_edge(text: str, output_path: str) -> bool:
    try:
        import edge_tts
    except ImportError:
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "edge-tts"], capture_output=True, timeout=40)
            import edge_tts
        except Exception:
            return False

    # Prioridade absoluta: pt-BR-AntonioNeural com timbre 100% natural (sem pitch-shift artificial de robô)
    for voice in VOICES:
        try:
            communicate = edge_tts.Communicate(text, voice=voice, pitch="-5Hz", rate="+2%")
            await communicate.save(output_path)
            if os.path.exists(output_path) and os.path.getsize(output_path) > 100:
                return True
        except Exception:
            try:
                communicate = edge_tts.Communicate(text, voice=voice)
                await communicate.save(output_path)
                if os.path.exists(output_path) and os.path.getsize(output_path) > 100:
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
            communicate = edge_tts.Communicate(text, voice="pt-BR-AntonioNeural", pitch="-5Hz", rate="+2%")
            await communicate.save(output_path)
            if os.path.exists(output_path) and os.path.getsize(output_path) > 100:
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
