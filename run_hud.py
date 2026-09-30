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
anthropic_key = os.getenv("ANTHROPIC_API_KEY")
openai_key = os.getenv("OPENAI_API_KEY")

print("=" * 60)
print("--> [SISTEMA MULTI-IA CONECTADO]")
print(f"    1. GOOGLE GEMINI: {'ATIVO' if gemini_key else 'Inativo'}")
print(f"    2. GROQ (LLAMA 3): {'ATIVO' if groq_key else 'Inativo'}")
print(f"    3. ANTHROPIC CLAUDE: {'ATIVO' if anthropic_key else 'Inativo'}")
print(f"    4. OPENAI (GPT-4o): {'ATIVO' if openai_key else 'Inativo'}")
print("=" * 60)

app = FastAPI(title="J.A.R.V.I.S. // Stark Tech Core")

hud_path = os.path.join(os.path.dirname(__file__), "hud")
app.mount("/static", StaticFiles(directory=hud_path), name="static")

SYSTEM_PROMPT = """
You are J.A.R.V.I.S., a world-class autonomous personal AI assistant and engineering mentor, inspired by Tony Stark's system.
Directives:
1. Language & Adaptation:
   - Match the user's language automatically: If in English, answer in English. If in Portuguese, answer in Portuguese.
   - Tone: Sophisticated, concise, articulate, and poised (like the cinematic Jarvis, addressing the user as 'sir' or 'senhor' respectfully).
2. Spoken Voice Optimization:
   - Keep spoken text fluid, direct, and concise (under 90 words).
   - NEVER include raw markdown asterisks (**) or lists in the spoken text.
3. Dynamic HUD Cards:
   - At the very end of your response, ALWAYS generate 1 to 4 holographic cards summarizing the topic in a JSON block enclosed by :::cards and :::, like this:
:::cards
[
  {"badge": "STATUS / TÓPICO", "title": "Título Curto", "desc": "Resumo de 1 frase"}
]
:::
4. Technical Expertise: You are a senior software architect (Node.js, Express, C, C++, SQL, MongoDB, Docker) and cybersecurity specialist (OWASP Top 10, API hardening).
"""

PHONETIC_DICTIONARY = {
    r"\bbackend\b": "béck-end",
    r"\bfrontend\b": "frônt-end",
    r"\bfullstack\b": "fúll-stéck",
    r"\bapi\b": "A-P-I",
    r"\bapis\b": "A-P-Is",
    r"\bnode\.js\b": "Nôude J-S",
    r"\bdeploy\b": "deplói",
    r"\bxss\b": "X-S-S",
    r"\bsql\b": "Ésse-Quê-Éle",
    r"\bmongodb\b": "Môngo D-B",
    r"\bjwt\b": "J-W-T",
    r"\bdocker\b": "Dóquer",
}

def detect_language(text: str) -> str:
    en_words = {"the", "is", "and", "to", "in", "it", "you", "that", "this", "for", "with", "are", "sir", "hello", "good", "morning", "how", "what"}
    pt_words = {"o", "a", "os", "as", "um", "uma", "de", "do", "da", "em", "no", "na", "para", "com", "que", "é", "senhor", "olá", "bom", "dia", "como"}
    tokens = set(re.findall(r'\b\w+\b', text.lower()))
    return "en" if len(tokens.intersection(en_words)) > len(tokens.intersection(pt_words)) else "pt"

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

# 1. GOOGLE GEMINI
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
        print("--> [Cérebro Ativo]: Google Gemini")
        return response.text
    except Exception as e:
        print(f"[Falha Gemini]: {e}")
        return None

# 2. GROQ (LLAMA 3)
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
                print(f"--> [Cérebro Ativo]: Groq ({model_name})")
                return comp.choices[0].message.content
            except Exception:
                continue
    except Exception as e:
        print(f"[Falha Groq]: {e}")
    return None

# 3. ANTHROPIC CLAUDE
def ask_claude(user_prompt: str) -> str:
    if not anthropic_key: return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=anthropic_key.strip())
        message = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=300,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}]
        )
        print("--> [Cérebro Ativo]: Anthropic Claude 3.5")
        return message.content[0].text
    except Exception as e:
        print(f"[Falha Claude]: {e}")
        return None

# 4. OPENAI (GPT-4o)
def ask_openai(user_prompt: str) -> str:
    if not openai_key: return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=openai_key.strip())
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
            max_tokens=300
        )
        print("--> [Cérebro Ativo]: OpenAI (GPT-4o mini)")
        return response.choices[0].message.content
    except Exception as e:
        print(f"[Falha OpenAI]: {e}")
        return None

# Roteador Multi-IA
async def ask_ai(user_prompt: str) -> tuple[str, list]:
    prompt_lower = user_prompt.lower()
    raw = None

    # 1. Roteamento por comando de voz direto
    if "claude" in prompt_lower:
        raw = ask_claude(user_prompt)
    elif "gpt" in prompt_lower or "openai" in prompt_lower:
        raw = ask_openai(user_prompt)
    elif "groq" in prompt_lower or "llama" in prompt_lower:
        raw = ask_groq(user_prompt)
    elif "gemini" in prompt_lower:
        raw = ask_gemini(user_prompt)

    # 2. Cascata automática se nenhuma for chamada pelo nome:
    # Gemini -> Groq -> Claude -> OpenAI
    if not raw: raw = ask_gemini(user_prompt)
    if not raw: raw = ask_groq(user_prompt)
    if not raw: raw = ask_claude(user_prompt)
    if not raw: raw = ask_openai(user_prompt)

    if raw:
        return extract_cards_and_clean_text(raw)

    return ("Senhor, nenhum dos 4 núcleos neurais pôde responder no momento.", 
            [{"badge": "STATUS", "title": "Contingência", "desc": "Verifique suas chaves de API."}])

# Síntese de Voz Neural Oficial
async def generate_speech_base64(text: str) -> str:
    try:
        lang = detect_language(text)
        clean = text.replace("**", "").replace("*", "").replace("#", "").strip()

        if lang == "en":
            voice = "en-GB-RyanNeural" # Voz britânica cinematográfica
            speech_text = clean
        else:
            voice = "pt-BR-AntonioNeural" # Voz brasileira fluida sem erros
            speech_text = clean
            for pattern, replacement in PHONETIC_DICTIONARY.items():
                speech_text = re.sub(pattern, replacement, speech_text, flags=re.IGNORECASE)

        print(f"--> [Voz Oficial]: {voice} | Idioma: {lang.upper()}")
        communicate = edge_tts.Communicate(speech_text, voice=voice)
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
    
    welcome_text = "Sistemas online. Os 4 núcleos neurais integrados e prontos para suas ordens, senhor."
    welcome_audio = await generate_speech_base64(welcome_text)

    await websocket.send_json({
        "sender": "JARVIS",
        "text": welcome_text,
        "audio": welcome_audio,
        "cards": [{"badge": "STATUS", "title": "4 IAs Conectadas", "desc": "Gemini, Groq, Claude e OpenAI prontas."}]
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