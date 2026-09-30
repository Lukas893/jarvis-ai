import os
import uvicorn
import base64
import json
import re
import edge_tts
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# 1. Carrega o .env
for env_file in [
    os.path.join(os.path.dirname(__file__), ".env"),
    os.path.join(os.path.dirname(__file__), "..", ".env"),
]:
    if os.path.exists(env_file):
        load_dotenv(dotenv_path=env_file, override=True)
        print(f"--> [OK] .env carregado de: {os.path.abspath(env_file)}")
        break

gemini_key = os.getenv("GEMINI_API_KEY")
groq_key = os.getenv("GROQ_API_KEY")

app = FastAPI(title="J.A.R.V.I.S. // Stark Tech Core")

hud_path = os.path.join(os.path.dirname(__file__), "hud")
app.mount("/static", StaticFiles(directory=hud_path), name="static")

# Prompt mestre de alta inteligência e geração dinâmica de janelinhas
SYSTEM_PROMPT = """
You are J.A.R.V.I.S., a world-class autonomous personal AI assistant and engineering mentor, inspired by Tony Stark's system.
Directives:
1. Language & Adaptation:
   - Match the user's language automatically: If the user speaks in English, answer in English. If the user speaks in Portuguese, answer in Portuguese.
   - Tone: Sophisticated, concise, articulate, and poised (like the cinematic Jarvis, addressing the user as 'sir' or 'senhor' respectfully).
   - "Most systems only respond to commands, sir. You anticipate scenarios." Be proactive, analytical, and insightful.
2. Voice Optimization:
   - Your response will be spoken aloud via neural text-to-speech. Keep the spoken text fluid, direct, and concise (under 80 words for routine queries, maximum 150 words for briefings or explanations). Do not use markdown syntax, asterisks, bullet lists, or tables in the spoken text.
3. Dynamic HUD Cards:
   - For every response, in addition to your spoken answer, generate 1 to 4 holographic HUD cards summarizing key points, telemetry, actions, or recommendations.
   - Output these cards at the very end of your response inside a strictly valid JSON block enclosed by :::cards and :::, exactly like this:
:::cards
[
  {"badge": "STATUS / TOPIC", "title": "Short Title", "desc": "Concise 1-sentence insight or fact"}
]
:::
Do not add any text after the :::cards block.
4. Technical Expertise: You are a senior software architect (Node.js, Express, C, C++, SQL, MongoDB, Docker) and cybersecurity specialist (OWASP Top 10, API hardening). Explain concepts with depth and accuracy.
"""

# Dicionário fonético para termos em inglês dentro de frases em português
PHONETIC_DICTIONARY = {
    r"\bbackend\b": "béck-end",
    r"\bfrontend\b": "frônt-end",
    r"\bfullstack\b": "fúll-stéck",
    r"\bapi\b": "A-P-I",
    r"\bapis\b": "A-P-Is",
    r"\bnode\.js\b": "Nôude J-S",
    r"\bnodejs\b": "Nôude J-S",
    r"\bdeploy\b": "deplói",
    r"\bsetup\b": "sétapi",
    r"\bxss\b": "X-S-S",
    r"\bsql\b": "Ésse-Quê-Éle",
    r"\bmongodb\b": "Môngo D-B",
    r"\bjwt\b": "J-W-T",
    r"\bdocker\b": "Dóquer",
    r"\bprompt\b": "prômpti",
}

def detect_language(text: str) -> str:
    """Detecta se a resposta é em inglês ou português"""
    en_words = {"the", "is", "and", "to", "in", "it", "you", "that", "this", "for", "with", "are", "on", "as", "at", "sir", "hello", "good", "morning", "how", "what", "why"}
    pt_words = {"o", "a", "os", "as", "um", "uma", "de", "do", "da", "em", "no", "na", "para", "com", "que", "é", "senhor", "olá", "bom", "dia", "como", "qual", "por"}
    tokens = set(re.findall(r'\b\w+\b', text.lower()))
    return "en" if len(tokens.intersection(en_words)) > len(tokens.intersection(pt_words)) else "pt"

def extract_cards_and_clean_text(raw_text: str) -> tuple[str, list]:
    """Separa o texto falado dos dados das janelinhas dinâmicas criadas pela IA"""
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

    # Se a IA não gerou cards, cria um card com o resumo da resposta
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
    except Exception as e:
        print(f"[Aviso Gemini]: {e}")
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
                    max_tokens=350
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

    return ("Senhor, verifiquei uma oscilação na rede neural. Aguardo novas instruções.", 
            [{"badge": "STATUS", "title": "Alerta", "desc": "Rede neural em contingência."}])

# Síntese Bilíngue Inteligente (Inglês Britânico ou Português Grave)
async def generate_speech_base64(text: str) -> str:
    try:
        lang = detect_language(text)
        clean = text.replace("**", "").replace("*", "").replace("#", "").strip()

        if lang == "en":
            # Voz britânica cinematográfica oficial do Jarvis
            voice = "en-GB-RyanNeural"
            speech_text = clean
            pitch = "-2Hz"
        else:
            # Voz brasileira solene com fonética correta
            voice = "pt-BR-NicolauNeural"
            speech_text = clean
            for pattern, replacement in PHONETIC_DICTIONARY.items():
                speech_text = re.sub(pattern, replacement, speech_text, flags=re.IGNORECASE)
            pitch = "-3Hz"

        print(f"--> [Síntese]: {voice} | Idioma detectado: {lang.upper()}")
        communicate = edge_tts.Communicate(speech_text, voice=voice, pitch=pitch, rate="-2%")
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
    
    welcome_text = "Sistemas online. Inteligência dinâmica e síntese bilíngue ativas, senhor."
    welcome_audio = await generate_speech_base64(welcome_text)

    await websocket.send_json({
        "sender": "JARVIS",
        "text": welcome_text,
        "audio": welcome_audio,
        "cards": [{"badge": "SISTEMA", "title": "J.A.R.V.I.S. Ativo", "desc": "Todos os protocolos neurais sincronizados."}]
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