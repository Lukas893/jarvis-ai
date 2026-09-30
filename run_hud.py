import os
import uvicorn
import base64
import json
import re
import edge_tts
import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Carrega o .env
for env_file in [
    os.path.join(os.path.dirname(__file__), ".env"),
    os.path.join(os.path.dirname(__file__), "..", ".env"),
]:
    if os.path.exists(env_file):
        load_dotenv(dotenv_path=env_file, override=True)
        break

gemini_key = os.getenv("GEMINI_API_KEY")
groq_key = os.getenv("GROQ_API_KEY")
eleven_key = os.getenv("ELEVENLABS_API_KEY")
voice_id = os.getenv("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB")

app = FastAPI(title="J.A.R.V.I.S. // Stark Core HUD")

hud_path = os.path.join(os.path.dirname(__file__), "hud")
app.mount("/static", StaticFiles(directory=hud_path), name="static")

SYSTEM_PROMPT = """
You are J.A.R.V.I.S., a world-class autonomous personal AI assistant and engineering mentor, inspired by Tony Stark's system.
Directives:
1. Tone & Identity: Sophisticated, concise, articulate, and poised (like the cinematic Jarvis, addressing the user as 'sir' or 'senhor' respectfully).
2. Spoken Voice: Fluid, direct, natural. Never include markdown asterisks (**) or bullet points in the spoken text.
3. Special Queries:
   - If asked about health ("como está minha saúde?"): Report biological readiness, heart rate (70 BPM), sleep cycle (98% efficiency), and oxygen saturation (95.9%), echoing the diagnostic flow.
   - If asked about engineering/cybersecurity: Explain with senior architecture depth (Node.js, C, OWASP Top 10).
4. Dynamic HUD Cards:
   At the very end of your response, generate 1 to 3 telemetry cards in JSON format enclosed by :::cards and ::::
:::cards
[
  {"badge": "STATUS / SAÚDE / CÓDIGO", "title": "Título Curto", "desc": "Resumo de 1 frase"}
]
:::
"""

def extract_cards_and_clean_text(raw_text: str) -> tuple[str, list]:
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
        cards = [{"badge": "TELEMETRIA", "title": "Análise Concluída", "desc": speech_text[:140] + "..."}]

    return speech_text, cards

def ask_gemini(user_prompt: str) -> str:
    if not gemini_key: return None
    try:
        from google import genai
        client = genai.Client(api_key=gemini_key.strip())
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=user_prompt,
            config={'system_instruction': SYSTEM_PROMPT}
        )
        return response.text
    except Exception:
        try:
            response = client.models.generate_content(
                model='gemini-3-flash-preview',
                contents=user_prompt,
                config={'system_instruction': SYSTEM_PROMPT}
            )
            return response.text
        except Exception:
            return None

def ask_groq(user_prompt: str) -> str:
    if not groq_key: return None
    try:
        from groq import Groq
        client = Groq(api_key=groq_key.strip())
        for model_name in ["llama-3.1-8b-instant", "llama-3.2-3b-preview"]:
            try:
                comp = client.chat.completions.create(
                    model=model_name,
                    messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
                    max_tokens=300
                )
                return comp.choices[0].message.content
            except Exception:
                continue
    except Exception:
        pass
    return None

async def ask_ai(user_prompt: str) -> tuple[str, list]:
    raw_response = ask_gemini(user_prompt)
    if not raw_response:
        raw_response = ask_groq(user_prompt)

    if raw_response:
        return extract_cards_and_clean_text(raw_response)

    return ("Senhor, todos os sistemas operacionais estão ativos e aguardando ordens.", 
            [{"badge": "STATUS", "title": "Online", "desc": "Sistemas prontos."}])

# Síntese com a Voz de Cinema da ElevenLabs (com fallback automático se necessário)
async def generate_speech_base64(text: str) -> str:
    clean = text.replace("**", "").replace("*", "").replace("#", "").strip()

    # 1. ElevenLabs (Voz do cinema idêntica ao vídeo)
    if eleven_key:
        try:
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
            headers = {"xi-api-key": eleven_key.strip(), "Content-Type": "application/json"}
            data = {
                "text": clean,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {"stability": 0.55, "similarity_boost": 0.85}
            }
            async with httpx.AsyncClient() as client:
                resp = await client.post(url, headers=headers, json=data, timeout=12.0)
                if resp.status_code == 200:
                    print("--> [Voz Ativa]: ElevenLabs Multilingual v2 (Cinema)")
                    return base64.b64encode(resp.content).decode("utf-8")
                else:
                    print(f"[ElevenLabs Status]: {resp.status_code} - {resp.text}")
        except Exception as e_eleven:
            print(f"[ElevenLabs Erro]: {e_eleven}")

    # 2. Fallback Edge-TTS
    try:
        communicate = edge_tts.Communicate(clean, voice="pt-BR-AntonioNeural")
        audio_bytes = b""
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_bytes += chunk["data"]
        return base64.b64encode(audio_bytes).decode("utf-8")
    except Exception as e:
        print(f"[TTS Error]: {e}")
        return None

@app.api_route("/", methods=["GET", "HEAD"])
async def get_index():
    return FileResponse(os.path.join(hud_path, "index.html"))

@app.api_route("/health", methods=["GET", "HEAD"])
async def health():
    return {"status": "ok"}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    
    welcome_text = "Sistemas online. Leitura biométrica e síntese vocal de cinema ativas, senhor."
    welcome_audio = await generate_speech_base64(welcome_text)

    await websocket.send_json({
        "sender": "JARVIS",
        "text": welcome_text,
        "audio": welcome_audio,
        "cards": [{"badge": "BIOMETRIA", "title": "Sistemas Ativos", "desc": "Miras holográficas e câmera sincronizadas."}]
    })

    while True:
        try:
            data = await websocket.receive_json()
            user_text = data.get("text", "")
            if not user_text: continue
            
            print(f"[Voz Recebida]: {user_text}")
            reply_text, cards = await ask_ai(user_text)
            
            reply_audio = await generate_speech_base64(reply_text)
            await websocket.send_json({
                "sender": "JARVIS",
                "text": reply_text,
                "cards": cards,
                "audio": reply_audio
            })
        except (WebSocketDisconnect, RuntimeError):
            break
        except Exception:
            break

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7777))
    uvicorn.run("run_hud:app", host="0.0.0.0", port=port, reload=False)