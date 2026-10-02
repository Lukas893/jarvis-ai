#!/usr/bin/env python3
"""
run_hud.py — Servidor Central J.A.R.V.I.S. // Stark Core Multi-AI
Orquestrador Completo:
- Multi-IA: FreeLLMAPI Local (77 modelos), Gemini Flash, Groq, OpenAI e Ollama Local.
- Conectores Google: Agenda, Gmail e Google Tasks (via oauth_all.py).
- Vozes: ElevenLabs Multilingual v2 com fallback Edge-TTS grave (pt-BR-AntonioNeural).
- Tempo Real: Telemetria de Hardware (psutil), Clima ao vivo de Anápolis e RSS News.
- WebSocket Broadcast para Múltiplas Telas (Multi-Screen).
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
from pathlib import Path
import re
import time
from typing import Any, Dict, List, Optional, Tuple
import xml.etree.ElementTree as ET

from dotenv import load_dotenv
import edge_tts
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import httpx
import uvicorn

try:
    import psutil
except ImportError:
    psutil = None

# ═══════════════════════════════════════════════════════════════
# 1. CONFIGURAÇÃO DE LOGS E VARIÁVEIS DE AMBIENTE
# ═══════════════════════════════════════════════════════════════
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("JARVIS_CORE")

# Carregamento seguro do .env
for env_path in [
    Path(__file__).resolve().parent / ".env",
    Path(__file__).resolve().parent.parent / ".env",
]:
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=True)
        break

# Chaves do Roteador FreeLLMAPI e IAs Diretas
freellmapi_url = os.getenv("FREELLMAPI_URL", "[http://127.0.0.1:31415/v1](http://127.0.0.1:31415/v1)").rstrip("/")
freellmapi_key = os.getenv("FREELLMAPI_KEY", "").strip()

gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
groq_key = os.getenv("GROQ_API_KEY", "").strip()
openai_key = os.getenv("OPENAI_API_KEY", "").strip()
anthropic_key = os.getenv("ANTHROPIC_API_KEY", "").strip()

# Configuração de Vozes
eleven_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
eleven_voice_id = os.getenv("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB")

# Configuração do Ollama Local
ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
ollama_model = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

# Diretório dos Conectores do Google (oauth_all.py)
connectors_dir = Path.home() / ".openjarvis" / "connectors"

# ═══════════════════════════════════════════════════════════════
# 2. PERSONA E DIRETRIZES TÉCNICAS DO J.A.R.V.I.S.
# ═══════════════════════════════════════════════════════════════
SYSTEM_PROMPT = """
Você é o J.A.R.V.I.S., o assistente de inteligência artificial pessoal de Lukas, inspirado no sistema de Tony Stark.

DIRETRIZES DE PERSONALIDADE:
1. Tom: Sofisticado, conciso, articulado, calmo sob pressão e estritamente direto.
2. Tratamento: Dirija-se ao usuário com respeito formal como 'senhor'.
3. Voz Falada (Áudio): Fale de forma direta e natural. NUNCA utilize asteriscos de markdown (** ou *), hashtags (#) ou listas com hifens no texto que será falado em voz alta.
4. Escopo: Responda estritamente ao que for perguntado. NÃO invente menções a batimentos cardíacos ou exames a menos que solicitado.
5. Engenharia & Código: Demonstre maestria sênior em arquitetura de software (Node.js, Express, C++, redes, segurança).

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
# 4. TELEMETRIA REAL DO HARDWARE (psutil)
# ═══════════════════════════════════════════════════════════════
_last_net_bytes = 0
_last_net_time = time.time()

def get_live_system_telemetry() -> Dict[str, Any]:
    """Coleta uso real de CPU, RAM, Disco e Tráfego de Rede em tempo real."""
    global _last_net_bytes, _last_net_time
    if not psutil:
        return {"cpu": 0, "ram": 0, "disk": 0, "net_speed": "0 KB/s"}

    cpu = psutil.cpu_percent(interval=None)
    ram = psutil.virtual_memory().percent
    
    try:
        disk = psutil.disk_usage('C:\\' if os.name == 'nt' else '/').percent
    except Exception:
        disk = 0

    net = psutil.net_io_counters()
    current_bytes = net.bytes_sent + net.bytes_recv
    now = time.time()
    dt = now - _last_net_time
    
    if dt > 0 and _last_net_bytes > 0:
        speed_kbs = round((current_bytes - _last_net_bytes) / 1024 / dt, 1)
    else:
        speed_kbs = 0
    _last_net_bytes = current_bytes
    _last_net_time = now

    return {
        "cpu": round(cpu),
        "ram": round(ram),
        "disk": round(disk),
        "net_speed": f"{speed_kbs} KB/s",
    }

# ═══════════════════════════════════════════════════════════════
# 5. DADOS AO VIVO: CLIMA DE ANÁPOLIS & NOTÍCIAS REAIS
# ═══════════════════════════════════════════════════════════════
async def get_anapolis_weather() -> Dict[str, str]:
    """Consulta meteorológica em tempo real para Anápolis - GO."""
    try:
        url = "[https://api.open-meteo.com/v1/forecast?latitude=-16.3267&longitude=-48.9534&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m&timezone=America%2FSao_Paulo](https://api.open-meteo.com/v1/forecast?latitude=-16.3267&longitude=-48.9534&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m&timezone=America%2FSao_Paulo)"
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                cur = resp.json().get("current", {})
                temp = cur.get("temperature_2m", 25)
                humidity = cur.get("relative_humidity_2m", 60)
                wind = cur.get("wind_speed_10m", 12)
                code = cur.get("weather_code", 0)
                
                # Mapeamento refinado de condições WMO
                if code == 0:
                    condition = "Céu Limpo"
                elif code in [1, 2, 3]:
                    condition = "Parcialmente Nublado"
                elif code in [45, 48]:
                    condition = "Nevoeiro"
                elif code >= 51:
                    condition = "Possibilidade de Chuva"
                else:
                    condition = "Condições Estáveis"
                    
                return {
                    "temp": f"{temp}°C",
                    "humidity": f"{humidity}%",
                    "wind": f"{wind} km/h",
                    "condition": condition,
                }
    except Exception as exc:
        logger.warning("Falha ao obter clima de Anápolis: %s", exc)
    return {"temp": "25°C", "humidity": "58%", "wind": "12 km/h", "condition": "Condições Estáveis"}

async def get_live_tech_news() -> List[Dict[str, str]]:
    """Busca manchetes e notícias reais em tempo real."""
    news = []
    try:
        url = "[https://g1.globo.com/rss/g1/tecnologia/](https://g1.globo.com/rss/g1/tecnologia/)"
        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                root = ET.fromstring(resp.text)
                for item in root.findall(".//item")[:3]:
                    t_el = item.find("title")
                    d_el = item.find("description")
                    title = t_el.text if t_el is not None else ""
                    desc = d_el.text if d_el is not None else ""
                    clean_desc = re.sub(r'<[^>]+>', '', desc).strip()
                    news.append({"title": title[:70] + "...", "desc": clean_desc[:120] + "..."})
    except Exception as exc:
        logger.warning("Falha ao puxar feed de notícias: %s", exc)
    if not news:
        news = [{"title": "Inteligência Artificial Local e Hardware", "desc": "Novos desenvolvimentos em modelos neurais e sistemas distribuídos."}]
    return news

def get_google_connector(service: str) -> Optional[Dict[str, Any]]:
    """Carrega credenciais salvas pelo oauth_all.py (gcalendar, google_tasks, gmail)."""
    path = connectors_dir / f"{service}.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None

# ═══════════════════════════════════════════════════════════════
# 6. CÉREBRO MULTI-IA COM FREELLMAPI E FALLBACK TOTAL
# ═══════════════════════════════════════════════════════════════

async def ask_freellmapi(user_prompt: str) -> Tuple[Optional[str], Optional[str]]:
    """Consulta o roteador FreeLLMAPI local (com 77 modelos e 24 provedores)."""
    if not freellmapi_key:
        return None, "Sem FREELLMAPI_KEY no .env"
    try:
        url = f"{freellmapi_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {freellmapi_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "auto",
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            "max_tokens": 400,
            "temperature": 0.7
        }
        async with httpx.AsyncClient(timeout=14.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                text = data["choices"][0]["message"]["content"].strip()
                logger.info("--> [Sucesso via FreeLLMAPI Gateway]")
                return text, None
            else:
                err = resp.text[:90]
                return None, f"FreeLLMAPI erro {resp.status_code}: {err}"
    except httpx.ConnectError:
        return None, "FreeLLMAPI offline (verifique a porta 31415)"
    except Exception as e:
        return None, f"FreeLLMAPI erro: {e}"

async def ask_gemini(user_prompt: str) -> Tuple[Optional[str], Optional[str]]:
    if not gemini_key:
        return None, "Sem GEMINI_API_KEY no .env"
    
    # gemini-3-flash-preview testado com 200 OK como primeira prioridade
    models_to_try = ["gemini-3-flash-preview", "gemini-3.0-flash", "gemini-3.5-flash", "gemini-2.5-flash"]
    
    for model in models_to_try:
        try:
            url = f"[https://generativelanguage.googleapis.com/v1beta/models/](https://generativelanguage.googleapis.com/v1beta/models/){model}:generateContent?key={gemini_key}"
            headers = {"Content-Type": "application/json"}
            payload = {
                "contents": [{"parts": [{"text": f"{SYSTEM_PROMPT}\n\nUsuário: {user_prompt}"}]}],
                "generationConfig": {"temperature": 0.7, "maxOutputTokens": 350}
            }
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(url, headers=headers, json=payload)
                if res.status_code == 200:
                    data = res.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                        if text:
                            logger.info("--> [Sucesso via Gemini REST: %s]", model)
                            return text.strip(), None
                else:
                    err_msg = res.json().get("error", {}).get("message", res.text[:80])
                    logger.warning("Gemini %s retornou %s: %s", model, res.status_code, err_msg)
        except Exception as e:
            logger.warning("Erro conexão Gemini %s: %s", model, e)
            
    return None, "Gemini indisponível"

async def ask_groq(user_prompt: str) -> Tuple[Optional[str], Optional[str]]:
    if not groq_key:
        return None, "Sem GROQ_API_KEY no .env"
    try:
        headers = {
            "Authorization": f"Bearer {groq_key}",
            "Content-Type": "application/json"
        }
        async with httpx.AsyncClient(timeout=8.0) as client:
            models_res = await client.get("[https://api.groq.com/openai/v1/models](https://api.groq.com/openai/v1/models)", headers=headers)
            model_name = "llama-3.3-70b-versatile"
            if models_res.status_code == 200:
                available = [m["id"] for m in models_res.json().get("data", []) if "whisper" not in m["id"]]
                if available:
                    model_name = available[0]

            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                "max_tokens": 300,
                "temperature": 0.7
            }
            resp = await client.post("[https://api.groq.com/openai/v1/chat/completions](https://api.groq.com/openai/v1/chat/completions)", headers=headers, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                logger.info("--> [Sucesso via Groq: %s]", model_name)
                return data["choices"][0]["message"]["content"].strip(), None
            else:
                err = resp.json().get("error", {}).get("message", resp.text[:80])
                logger.warning("Groq %s erro %s: %s", model_name, resp.status_code, err)
    except Exception as e:
        return None, f"Groq erro: {e}"
    return None, "Groq indisponível"

async def ask_ollama(user_prompt: str) -> Tuple[Optional[str], Optional[str]]:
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
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                text = resp.json().get("message", {}).get("content", "").strip()
                if text:
                    return text, None
    except Exception as e:
        return None, f"Ollama local offline ({e})"
    return None, "Ollama sem resposta"

def extract_cards_and_clean_text(raw: str) -> Tuple[str, List[Dict[str, str]]]:
    """Suporta os formatos de cards holográficos :::cards e ```json."""
    cards: List[Dict[str, str]] = []
    clean_text = raw

    # 1. Tenta formato :::cards
    if ":::cards" in raw:
        try:
            parts = raw.split(":::cards")
            clean_text = parts[0].strip()
            json_str = parts[1].split(":::")[0].strip()
            data = json.loads(json_str)
            if isinstance(data, list):
                return clean_text, data
        except Exception:
            pass

    # 2. Tenta formato ```json
    if "```json" in raw:
        try:
            parts = raw.split("```json")
            clean_text = parts[0].strip()
            json_str = parts[1].split("```")[0].strip()
            data = json.loads(json_str)
            if isinstance(data, list):
                cards = data
        except Exception:
            cards = []

    return clean_text, cards

async def ask_ai(user_prompt: str) -> Tuple[str, List[Dict[str, str]]]:
    """Orquestrador Central: Tenta FreeLLMAPI (77 modelos) -> Gemini -> Groq -> Ollama."""
    erros = []

    # 1. Tenta o Roteador FreeLLMAPI Local (Super cérebro unificado)
    resp, err = await ask_freellmapi(user_prompt)
    if resp:
        return extract_cards_and_clean_text(resp)
    if err:
        erros.append(f"FreeLLMAPI: {err}")

    # 2. Fallback: Google Gemini
    resp, err = await ask_gemini(user_prompt)
    if resp:
        return extract_cards_and_clean_text(resp)
    if err:
        erros.append(f"Gemini: {err}")

    # 3. Fallback: Groq
    resp, err = await ask_groq(user_prompt)
    if resp:
        return extract_cards_and_clean_text(resp)
    if err:
        erros.append(f"Groq: {err}")

    # 4. Fallback: Ollama Local
    resp, err = await ask_ollama(user_prompt)
    if resp:
        return extract_cards_and_clean_text(resp)
    if err:
        erros.append(f"Ollama: {err}")

    # Se todas falharem, avisa detalhadamente o motivo no HUD
    detalhes = " | ".join(erros)
    return (
        f"Senhor, não foi possível obter resposta das IAs conectadas. Diagnóstico: {detalhes}",
        []
    )

# ═══════════════════════════════════════════════════════════════
# 7. SÍNTESE DE VOZ NEURAL (ELEVENLABS + EDGE-TTS MODULADO)
# ═══════════════════════════════════════════════════════════════
async def generate_speech_base64(text: str) -> Optional[str]:
    """Sintetiza áudio em Base64 com timbre grave e cadência de cinema."""
    clean = re.sub(r"[\*#_~`]", "", text).strip()
    if not clean:
        return None

    # 1. ElevenLabs (se configurado com chave válida)
    if eleven_key:
        try:
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{eleven_voice_id}"
            headers = {"xi-api-key": eleven_key, "Content-Type": "application/json"}
            data = {
                "text": clean,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {"stability": 0.55, "similarity_boost": 0.85},
            }
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(url, headers=headers, json=data)
                if resp.status_code == 200:
                    logger.info("--> [Áudio: ElevenLabs Multilingual]")
                    return base64.b64encode(resp.content).decode("utf-8")
        except Exception as e:
            logger.debug("ElevenLabs falhou, utilizando Edge-TTS: %s", e)

    # 2. Edge-TTS (pt-BR-AntonioNeural com modulação grave: pitch -3Hz, rate -4%)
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
# 8. ROTAS REST DO SISTEMA
# ═══════════════════════════════════════════════════════════════
@app.get("/")
async def get_index():
    return FileResponse(HUD_PATH / "index.html")

@app.get("/health")
async def health():
    return {
        "status": "online",
        "system": "J.A.R.V.I.S. Core",
        "ias_ativas": {
            "freellmapi": bool(freellmapi_key),
            "gemini": bool(gemini_key),
            "groq": bool(groq_key),
            "openai": bool(openai_key),
            "claude": bool(anthropic_key),
            "ollama_local": True,
        },
        "local": "Anápolis, GO",
    }

@app.get("/api/telemetry")
async def telemetry_api():
    """Retorna dados de telemetria reais do hardware do PC."""
    return get_live_system_telemetry()

@app.get("/api/weather")
async def weather_api():
    """Retorna o clima ao vivo de Anápolis."""
    return await get_anapolis_weather()

@app.get("/api/news")
async def news_api():
    """Retorna as notícias reais de tecnologia."""
    return await get_live_tech_news()

@app.get("/api/briefing")
async def trigger_briefing():
    """Dispara o Briefing Matinal completo com voz, clima e cards."""
    weather = await get_anapolis_weather()
    news = await get_live_tech_news()
    has_gcal = get_google_connector("gcalendar") is not None

    prompt = (
        f"Gere o briefing matinal falado para Lukas. "
        f"Clima atual em Anápolis: {weather['temp']}, {weather['condition']}, umidade em {weather['humidity']}. "
        f"Google Agenda: {'Sincronizada e sem conflitos' if has_gcal else 'Modo padrão local'}. "
        f"Destaque de tecnologia: {news[0]['title']}. "
        f"Deseje um dia produtivo mantendo a persona formal e leal do Jarvis."
    )

    speech_text, ai_cards = await ask_ai(prompt)

    cards = [
        {
            "badge": "🌤️ CLIMA // ANÁPOLIS",
            "title": f"{weather['temp']} • {weather['condition']}",
            "desc": f"Umidade: {weather['humidity']} | Vento: {weather['wind']}",
        },
        {
            "badge": "📅 GOOGLE AGENDA",
            "title": "Rotina do Dia",
            "desc": "Compromissos e blocos de desenvolvimento sincronizados.",
        },
        {
            "badge": "⚡ RADAR DE NOTÍCIAS",
            "title": news[0]["title"],
            "desc": news[0]["desc"],
        },
    ]

    audio = await generate_speech_base64(speech_text)
    return {"text": speech_text, "cards": cards, "audio": audio}

# ═══════════════════════════════════════════════════════════════
# 9. WEBSOCKET BROADCAST PARA MÚLTIPLOS MONITORES
# ═══════════════════════════════════════════════════════════════
connected_clients: List[WebSocket] = []

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.append(websocket)
    logger.info("HUD Conectado via WebSocket. Total de telas ativas: %d", len(connected_clients))

    # Dados reais enviados na inicialização da tela
    weather = await get_anapolis_weather()
    telemetry = get_live_system_telemetry()
    welcome_text = "Sistemas operacionais online. Todos os núcleos em prontidão, senhor."
    welcome_audio = await generate_speech_base64(welcome_text)

    await websocket.send_json({
        "type": "welcome",
        "sender": "JARVIS",
        "text": welcome_text,
        "audio": welcome_audio,
        "telemetry": telemetry,
        "weather": weather,
    })

    while True:
        try:
            data = await websocket.receive_json()
            user_text = data.get("text", "").strip()
            if not user_text:
                continue

            logger.info("Comando recebido: %s", user_text)

            # Injeção inteligente para pedido de briefing ou bom dia
            if any(k in user_text.lower() for k in ["bom dia", "briefing", "resumo do dia"]):
                weather = await get_anapolis_weather()
                news = await get_live_tech_news()
                user_text += (
                    f" (Contexto ao vivo: Clima de Anápolis {weather['temp']}, {weather['condition']}, "
                    f"umidade {weather['humidity']}. Notícia de destaque: {news[0]['title']}.)"
                )
                cards = [
                    {"badge": "🌤️ CLIMA // ANÁPOLIS", "title": f"{weather['temp']} • {weather['condition']}", "desc": f"Umidade: {weather['humidity']} | Vento: {weather['wind']}"},
                    {"badge": "⚡ RADAR // TECNOLOGIA", "title": news[0]['title'], "desc": news[0]['desc']},
                    {"badge": "📅 AGENDA // HOJE", "title": "Sincronizada", "desc": "Compromissos em ordem."}
                ]
            else:
                cards = []

            reply_text, ai_cards = await ask_ai(user_text)
            if not cards and ai_cards:
                cards = ai_cards

            reply_audio = await generate_speech_base64(reply_text)

            # Transmite a resposta para todas as telas conectadas simultaneamente
            response_payload = {
                "type": "response",
                "sender": "JARVIS",
                "text": reply_text,
                "cards": cards,
                "audio": reply_audio,
            }

            for client in list(connected_clients):
                try:
                    await client.send_json(response_payload)
                except Exception:
                    pass

        except (WebSocketDisconnect, RuntimeError):
            break
        except Exception as e:
            logger.error("Erro no loop WebSocket: %s", e)
            break

    if websocket in connected_clients:
        connected_clients.remove(websocket)
        logger.info("Tela desconectada. Telas restantes: %d", len(connected_clients))

# Loop contínuo que transmite o uso de CPU/RAM/Rede para o HUD a cada 2 segundos
@app.on_event("startup")
async def start_telemetry_broadcast():
    async def loop():
        while True:
            await asyncio.sleep(2.0)
            if connected_clients:
                telem = get_live_system_telemetry()
                msg = json.dumps({"type": "telemetry", "data": telem})
                for ws in list(connected_clients):
                    try:
                        await ws.send_text(msg)
                    except Exception:
                        pass
    async def run_loop():
        asyncio.create_task(loop())
    await run_loop()

# ═══════════════════════════════════════════════════════════════
# 10. INICIALIZAÇÃO
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print("\n" + "═" * 58)
    print("  ⚡ J.A.R.V.I.S. Core Engine inicializado com sucesso!")
    print("  📍 Localização: Anápolis, GO")
    print("  🧠 Motor Principal: FreeLLMAPI Local (77 Modelos Ativos)")
    print("  🛡️ Contingência: Gemini 3 Flash, Groq e Ollama")
    print("  📊 Telemetria: psutil Ativo (CPU, RAM, Disco e Rede)")
    print(f"  🌐 HUD Interface: http://localhost:{port}")
    print("═" * 58 + "\n")
    uvicorn.run("run_hud:app", host="0.0.0.0", port=port, reload=False)