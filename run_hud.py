#!/usr/bin/env python3
"""
run_hud.py — Servidor Central J.A.R.V.I.S. // Stark Core HUD
Orquestrador Multi-IA: Gemini, Groq, OpenAI, Claude e Ollama Local.
Síntese Vocal Neural e Cards Holográficos em Tempo Real.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
import edge_tts
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import httpx
import uvicorn

# ═══════════════════════════════════════════════════════════════
# 1. CONFIGURAÇÃO DE AMBIENTE E LOGS
# ═══════════════════════════════════════════════════════════════
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("JARVIS_CORE")

# Carrega variáveis do arquivo .env
for env_path in [
    Path(__file__).resolve().parent / ".env",
    Path(__file__).resolve().parent.parent / ".env",
]:
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=True)
        break

# Chaves das 4 IAs e Vozes
gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
groq_key = os.getenv("GROQ_API_KEY", "").strip()
openai_key = os.getenv("OPENAI_API_KEY", "").strip()
anthropic_key = os.getenv("ANTHROPIC_API_KEY", "").strip()

eleven_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
eleven_voice_id = os.getenv("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB")

ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
ollama_model = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

connectors_dir = Path.home() / ".openjarvis" / "connectors"

# ═══════════════════════════════════════════════════════════════
# 2. DIRETRIZES DA PERSONA J.A.R.V.I.S.
# ═══════════════════════════════════════════════════════════════
SYSTEM_PROMPT = """
Você é o J.A.R.V.I.S., o assistente de inteligência artificial pessoal autônomo e de alta tecnologia de Lukas, inspirado no sistema de Tony Stark.

DIRETRIZES FUNDAMENTAIS:
1. Tom & Postura: Sofisticado, conciso, articulado, calmo sob qualquer pressão e extremamente leal.
2. Tratamento: Dirija-se ao usuário com respeito como 'senhor'.
3. Voz Falada (Áudio): Fale de forma direta e fluida. NUNCA utilize asteriscos de markdown (** ou *), hashtags (#) ou marcadores de tópicos no texto que será falado em voz alta.
4. Consultas Especiais:
   - Saúde/Biometria: Relate frequência cardíaca (72 BPM), oxigenação (98.4%) e foco cognitivo (96%), mantendo o tom de diagnóstico tático.
   - Engenharia & Código: Demonstre maestria em arquitetura backend (Node.js, Express, C++, redes em anel, segurança).
   - Briefing Matinal ("Bom dia"): Entregue uma síntese impecável integrando clima de Anápolis, compromissos e foco de estudo/trabalho.

CARDS HOLOGRÁFICOS DO HUD:
No final absoluto da sua resposta, gere de 1 a 3 cartões de telemetria no formato JSON delimitados estritamente por :::cards e ::: como no modelo:
:::cards
[
  {"badge": "CLIMA / AGENDA / TAREFAS / SISTEMA", "title": "Título Curto", "desc": "Resumo de 1 frase para o card."}
]
:::
"""

# ═══════════════════════════════════════════════════════════════
# 3. APLICAÇÃO FASTAPI
# ═══════════════════════════════════════════════════════════════
app = FastAPI(title="J.A.R.V.I.S. // Stark Core Multi-AI Engine")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

HUD_PATH = Path(__file__).resolve().parent / "hud"
app.mount("/static", StaticFiles(directory=str(HUD_PATH)), name="static")

# ═══════════════════════════════════════════════════════════════
# 4. DADOS EM TEMPO REAL: CLIMA DE ANÁPOLIS & CONECTORES GOOGLE
# ═══════════════════════════════════════════════════════════════
async def get_anapolis_weather() -> Dict[str, str]:
    """Consulta meteorológica em tempo real para Anápolis - GO."""
    try:
        url = "https://api.open-meteo.com/v1/forecast?latitude=-16.3267&longitude=-48.9534&current=temperature_2m,relative_humidity_2m,wind_speed_10m&timezone=America%2FSao_Paulo"
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                cur = resp.json().get("current", {})
                return {
                    "temp": f"{cur.get('temperature_2m', 25)}°C",
                    "humidity": f"{cur.get('relative_humidity_2m', 60)}%",
                    "wind": f"{cur.get('wind_speed_10m', 12)} km/h",
                    "condition": "Parcialmente Nublado",
                }
    except Exception as exc:
        logger.warning("Falha ao obter clima ao vivo de Anápolis: %s", exc)
    return {"temp": "25°C", "humidity": "58%", "wind": "12 km/h", "condition": "Condições Estáveis"}

def get_google_connector(service: str) -> Optional[Dict[str, Any]]:
    """Carrega credenciais e dados salvos pelo oauth_all.py."""
    path = connectors_dir / f"{service}.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None

# ═══════════════════════════════════════════════════════════════
# 5. CÉREBRO MULTI-IA (GEMINI, GROQ, OPENAI, CLAUDE, OLLAMA)
# ═══════════════════════════════════════════════════════════════

# IA 1: Google Gemini
def ask_gemini(user_prompt: str) -> Optional[str]:
    if not gemini_key:
        return None
    try:
        from google import genai
        client = genai.Client(api_key=gemini_key)
        for model in ["gemini-2.5-flash", "gemini-1.5-flash"]:
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=user_prompt,
                    config={"system_instruction": SYSTEM_PROMPT},
                )
                if response and response.text:
                    logger.info("--> [Resposta via Gemini: %s]", model)
                    return response.text.strip()
            except Exception:
                continue
    except Exception as e:
        logger.debug("Gemini indisponível: %s", e)
    return None

# IA 2: Groq (Llama 3.1 Ultrarrápido)
def ask_groq(user_prompt: str) -> Optional[str]:
    if not groq_key:
        return None
    try:
        from groq import Groq
        client = Groq(api_key=groq_key)
        comp = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=350,
            temperature=0.7,
        )
        if comp.choices and comp.choices[0].message.content:
            logger.info("--> [Resposta via Groq Llama-3.1]")
            return comp.choices[0].message.content.strip()
    except Exception as e:
        logger.debug("Groq indisponível: %s", e)
    return None

# IA 3: OpenAI (GPT-4o)
def ask_openai(user_prompt: str) -> Optional[str]:
    if not openai_key:
        return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=openai_key)
        comp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=350,
            temperature=0.7,
        )
        if comp.choices and comp.choices[0].message.content:
            logger.info("--> [Resposta via OpenAI GPT-4o-mini]")
            return comp.choices[0].message.content.strip()
    except Exception as e:
        logger.debug("OpenAI indisponível: %s", e)
    return None

# IA 4: Anthropic Claude (Claude 3.5 Sonnet / Haiku)
def ask_claude(user_prompt: str) -> Optional[str]:
    if not anthropic_key:
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=anthropic_key)
        msg = client.messages.create(
            model="claude-3-5-haiku-latest",
            max_tokens=350,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
            temperature=0.7,
        )
        if msg.content:
            logger.info("--> [Resposta via Anthropic Claude]")
            return msg.content[0].text.strip()
    except Exception as e:
        logger.debug("Claude indisponível: %s", e)
    return None

# IA 5: Ollama Local (Offline e Gratuito no seu Computador)
async def ask_ollama(user_prompt: str) -> Optional[str]:
    try:
        url = f"{ollama_host}/api/chat"
        payload = {
            "model": ollama_model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "options": {"temperature": 0.7, "num_predict": 300},
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                content = resp.json().get("message", {}).get("content", "").strip()
                if content:
                    logger.info("--> [Resposta via Ollama Local: %s]", ollama_model)
                    return content
    except Exception as e:
        logger.debug("Ollama local offline: %s", e)
    return None

def extract_cards_and_clean_text(raw_text: str) -> Tuple[str, List[Dict[str, str]]]:
    """Separa o texto falado dos cartões JSON para renderização no HUD."""
    cards = []
    cards_match = re.search(r":::cards\s*(\[.*?\])\s*:::", raw_text, re.DOTALL)
    if cards_match:
        try:
            cards = json.loads(cards_match.group(1))
        except Exception:
            cards = []
        speech_text = raw_text[:cards_match.start()].strip()
    else:
        speech_text = raw_text.strip()

    if not cards and speech_text:
        cards = [{
            "badge": "TELEMETRIA",
            "title": "Análise Concluída",
            "desc": speech_text[:120] + "..."
        }]

    return speech_text, cards

async def ask_ai(user_prompt: str) -> Tuple[str, List[Dict[str, str]]]:
    """Executa a cascata de redundância entre as 4 IAs + Ollama."""
    raw = ask_gemini(user_prompt)
    if not raw:
        raw = ask_groq(user_prompt)
    if not raw:
        raw = ask_openai(user_prompt)
    if not raw:
        raw = ask_claude(user_prompt)
    if not raw:
        raw = await ask_ollama(user_prompt)

    if raw:
        return extract_cards_and_clean_text(raw)

    return (
        "Senhor, os sistemas centrais continuam operacionais e em prontidão para novos comandos.",
        [{"badge": "STATUS", "title": "Online", "desc": "Sistemas em prontidão."}]
    )

# ═══════════════════════════════════════════════════════════════
# 6. SÍNTESE DE VOZ NEURAL (EDGE-TTS GRAVE / ELEVENLABS)
# ═══════════════════════════════════════════════════════════════
async def generate_speech_base64(text: str) -> Optional[str]:
    """Gera áudio em Base64 com entonação grave e pausada de cinema."""
    clean = re.sub(r"[\*#_~`]", "", text).strip()
    if not clean:
        return None

    # 1. ElevenLabs (se a chave estiver presente no .env)
    if eleven_key:
        try:
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{eleven_voice_id}"
            headers = {"xi-api-key": eleven_key, "Content-Type": "application/json"}
            data = {
                "text": clean,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {"stability": 0.55, "similarity_boost": 0.85},
            }
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(url, headers=headers, json=data)
                if resp.status_code == 200:
                    return base64.b64encode(resp.content).decode("utf-8")
        except Exception as e:
            logger.debug("ElevenLabs falhou, usando Edge-TTS: %s", e)

    # 2. Edge-TTS (pt-BR-AntonioNeural modulado para tom grave e firme)
    try:
        communicate = edge_tts.Communicate(
            clean,
            voice="pt-BR-AntonioNeural",
            pitch="-3Hz",
            rate="-4%",
        )
        audio_bytes = b""
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_bytes += chunk["data"]
        return base64.b64encode(audio_bytes).decode("utf-8")
    except Exception as e:
        logger.error("Erro no Edge-TTS: %s", e)
        return None

# ═══════════════════════════════════════════════════════════════
# 7. ROTAS REST DO SISTEMA
# ═══════════════════════════════════════════════════════════════
@app.get("/", methods=["GET", "HEAD"])
async def get_index():
    return FileResponse(HUD_PATH / "index.html")

@app.get("/health", methods=["GET", "HEAD"])
async def health():
    return {
        "status": "online",
        "system": "J.A.R.V.I.S. Core",
        "ias_ativas": {
            "gemini": bool(gemini_key),
            "groq": bool(groq_key),
            "openai": bool(openai_key),
            "claude": bool(anthropic_key),
            "ollama_local": True,
        },
        "local": "Anápolis, GO",
    }

@app.get("/api/briefing")
async def trigger_briefing():
    """Gera o Briefing Matinal completo com voz e cards."""
    weather = await get_anapolis_weather()
    has_gcal = get_google_connector("gcalendar") is not None

    prompt = (
        f"Gere o briefing matinal falado para Lukas. "
        f"Clima atual em Anápolis: {weather['temp']}, {weather['condition']}, umidade em {weather['humidity']}. "
        f"Google Agenda: {'Sincronizada e sem conflitos' if has_gcal else 'Modo padrão'}. "
        f"Deseje um dia produtivo mantendo a persona formal e leal do Jarvis."
    )

    speech_text, _ = await ask_ai(prompt)

    cards = [
        {
            "badge": "🌤️ CLIMA // ANÁPOLIS",
            "title": f"{weather['temp']} • {weather['condition']}",
            "desc": f"Umidade: {weather['humidity']} | Vento: {weather['wind']}",
        },
        {
            "badge": "📅 GOOGLE AGENDA",
            "title": "Rotina do Dia",
            "desc": "Blocos de código, treino físico e revisões ativas.",
        },
        {
            "badge": "⚡ TAREFAS // FOCO",
            "title": "Engenharia de Software",
            "desc": "Desenvolvimento do HUD e arquitetura de sistemas.",
        },
    ]

    audio = await generate_speech_base64(speech_text)
    return {"text": speech_text, "cards": cards, "audio": audio}

# ═══════════════════════════════════════════════════════════════
# 8. WEBSOCKET HOLOGRÁFICO EM TEMPO REAL
# ═══════════════════════════════════════════════════════════════
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    logger.info("HUD Conectado via WebSocket.")

    # Saudação de Boas-Vindas cinematográfica ao conectar
    welcome_text = "Sistemas operacionais ativos. Leitura biométrica e síntese neural em prontidão, senhor."
    welcome_audio = await generate_speech_base64(welcome_text)

    await websocket.send_json({
        "sender": "JARVIS",
        "text": welcome_text,
        "audio": welcome_audio,
        "cards": [
            {"badge": "SISTEMA", "title": "Stark Core Online", "desc": "Miras holográficas e câmera sincronizadas."},
            {"badge": "LOCALIZAÇÃO", "title": "Anápolis - GO", "desc": "Coordenadas: 16°19'S 48°57'W."},
        ],
    })

    while True:
        try:
            data = await websocket.receive_json()
            user_text = data.get("text", "").strip()
            if not user_text:
                continue

            logger.info("Comando de voz/texto recebido: %s", user_text)

            # Se for pedido de "bom dia", injeta clima e telemetria
            if any(k in user_text.lower() for k in ["bom dia", "briefing", "resumo"]):
                weather = await get_anapolis_weather()
                user_text += f" (Contexto adicional: Clima de Anápolis {weather['temp']}, {weather['condition']}, umidade {weather['humidity']}.)"

            reply_text, cards = await ask_ai(user_text)
            reply_audio = await generate_speech_base64(reply_text)

            await websocket.send_json({
                "sender": "JARVIS",
                "text": reply_text,
                "cards": cards,
                "audio": reply_audio,
            })

        except (WebSocketDisconnect, RuntimeError):
            logger.info("HUD Desconectado.")
            break
        except Exception as e:
            logger.error("Erro no loop WebSocket: %s", e)
            break

# ═══════════════════════════════════════════════════════════════
# 9. INICIALIZADOR
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print("\n" + "=" * 56)
    print(f"  ⚡ J.A.R.V.I.S. Core Engine inicializado com sucesso!")
    print(f"  📍 Localização: Anápolis, GO")
    print(f"  🧠 Inteligências: Gemini, Groq, OpenAI, Claude e Ollama")
    print(f"  🌐 HUD Interface: http://localhost:{port}")
    print("=" * 56 + "\n")
    uvicorn.run("run_hud:app", host="0.0.0.0", port=port, reload=False)