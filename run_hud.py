import os
import uvicorn
import base64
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
openai_key = os.getenv("OPENAI_API_KEY")
anthropic_key = os.getenv("ANTHROPIC_API_KEY")

print("=" * 55)
print("--> [STATUS DOS 4 NÚCLEOS NEURAIS]")
print(f"    • GEMINI (Google 3 Flash):     {'ATIVO' if gemini_key else 'Desativado'}")
print(f"    • GROQ (Meta Llama 3 Ultra):    {'ATIVO' if groq_key else 'Desativado'}")
print(f"    • CLAUDE (Anthropic 3.5):       {'ATIVO' if anthropic_key else 'Desativado'}")
print(f"    • OPENAI (GPT-4o mini):         {'ATIVO' if openai_key else 'Desativado'}")
print("=" * 55)

app = FastAPI(title="J.A.R.V.I.S. // Stark Tech Multi-AI HUD")

hud_path = os.path.join(os.path.dirname(__file__), "hud")
app.mount("/static", StaticFiles(directory=hud_path), name="static")

SYSTEM_PROMPT = """
Você é o J.A.R.V.I.S., assistente pessoal de inteligência artificial de alta performance, inspirado no assistente do Homem de Ferro.
Diretrizes:
1. Personalidade: Mantenha um tom elegante, perspicaz, sofisticado e prestativo (como na dublagem clássica brasileira dos cinemas, tratando o usuário cordialmente por 'senhor').
2. Respostas para Voz: Seja direto, claro e conciso, ideal para reprodução em áudio.
3. Habilidades: Engenharia de software sênior (Node.js, Express, C, SQL, MongoDB) e cibersegurança (OWASP Top 10).
"""

# FUNÇÕES INDIVIDUAIS DE CADA UMA DAS 4 IAS:

def call_gemini(user_prompt: str) -> str:
    """Google Gemini 3 Flash - Rápido e Direto"""
    try:
        from google import genai
        client = genai.Client(api_key=gemini_key.strip())
        response = client.models.generate_content(
            model='gemini-3-flash-preview',
            contents=user_prompt,
            config={'system_instruction': SYSTEM_PROMPT}
        )
        print("--> [Cérebro Ativo]: Google Gemini 3 Flash")
        return response.text
    except Exception as e:
        print(f"[Falha Gemini]: {e}")
        return None

def call_groq(user_prompt: str) -> str:
    """Groq Llama 3 - Ultra Velocidade"""
    try:
        from groq import Groq
        client = Groq(api_key=groq_key.strip())
        completion = client.chat.completions.create(
            model="llama3-8b-8192",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            max_tokens=250
        )
        print("--> [Cérebro Ativo]: Groq (Llama 3)")
        return completion.choices[0].message.content
    except Exception as e:
        print(f"[Falha Groq]: {e}")
        return None

def call_claude(user_prompt: str) -> str:
    """Anthropic Claude 3.5 Sonnet"""
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=anthropic_key.strip())
        message = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=250,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}]
        )
        print("--> [Cérebro Ativo]: Anthropic Claude 3.5")
        return message.content[0].text
    except Exception as e:
        print(f"[Falha Claude]: {e}")
        return None

def call_openai(user_prompt: str) -> str:
    """OpenAI GPT-4o mini"""
    try:
        from openai import OpenAI
        client = OpenAI(api_key=openai_key.strip())
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            max_tokens=250
        )
        print("--> [Cérebro Ativo]: OpenAI (GPT-4o)")
        return response.choices[0].message.content
    except Exception as e:
        print(f"[Falha OpenAI]: {e}")
        return None

async def ask_ai(user_prompt: str) -> str:
    prompt_lower = user_prompt.lower()
    
    # 1. Roteamento explícito se você chamar o nome de uma IA específica
    if "claude" in prompt_lower and anthropic_key:
        res = call_claude(user_prompt)
        if res: return res
    elif "gpt" in prompt_lower and openai_key:
        res = call_openai(user_prompt)
        if res: return res
    elif "groq" in prompt_lower and groq_key:
        res = call_groq(user_prompt)
        if res: return res

    # 2. Roteamento automático rápido (Prioridade Gemini -> Groq -> Claude -> OpenAI)
    if gemini_key:
        res = call_gemini(user_prompt)
        if res: return res
        
    if groq_key:
        res = call_groq(user_prompt)
        if res: return res

    if anthropic_key:
        res = call_claude(user_prompt)
        if res: return res

    if openai_key:
        res = call_openai(user_prompt)
        if res: return res

    return "Senhor, verifiquei que nenhuma das IAs configuradas pôde responder no momento."

# Síntese de voz neural em português
async def generate_speech_base64(text: str) -> str:
    try:
        # Remove asteriscos para a voz não chiar ou hesitar
        clean_text = text.replace("**", "").replace("*", "").replace("#", "")
        communicate = edge_tts.Communicate(clean_text, voice="pt-BR-AntonioNeural")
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
    
    welcome_text = "Sistemas online. Todos os 4 núcleos de inteligência artificial integrados e prontos. Às suas ordens, senhor."
    try:
        welcome_audio = await generate_speech_base64(welcome_text)
        await websocket.send_json({
            "sender": "JARVIS",
            "text": welcome_text,
            "audio": welcome_audio,
            "state": "IDLE"
        })
    except (WebSocketDisconnect, RuntimeError):
        return

    while True:
        try:
            data = await websocket.receive_json()
            user_text = data.get("text", "")
            if not user_text:
                continue
                
            print(f"[Voz Recebida]: {user_text}")
            reply_text = await ask_ai(user_text)
            print(f"[Resposta]: {reply_text[:60]}...")
            
            reply_audio = await generate_speech_base64(reply_text)
            await websocket.send_json({
                "sender": "JARVIS",
                "text": reply_text,
                "audio": reply_audio,
                "state": "SPEAKING"
            })
        except (WebSocketDisconnect, RuntimeError):
            break
        except Exception:
            break

if __name__ == "__main__":
    uvicorn.run("run_hud:app", host="127.0.0.1", port=7777, reload=True)