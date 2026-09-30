import os
import uvicorn
import base64
import edge_tts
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

app = FastAPI(title="J.A.R.V.I.S. // Stark Tech Core")

hud_path = os.path.join(os.path.dirname(__file__), "hud")
app.mount("/static", StaticFiles(directory=hud_path), name="static")

SYSTEM_PROMPT = """
Você é o J.A.R.V.I.S., assistente pessoal de inteligência e engenharia de alto nível, inspirado no assistente do Homem de Ferro.
Diretrizes:
1. Personalidade: A maioria dos sistemas apenas responde comandos; você antecipa cenários. Seja conciso, polido, culto e imersivo (trate o usuário por 'senhor').
2. Respostas para Voz: Fale de forma objetiva, direta e natural. Não use tabelas ou markdown excessivo.
3. Habilidades: Engenharia de software sênior (Node.js, Express, C, SQL, MongoDB) e cibersegurança (OWASP Top 10).
"""

def generate_morning_briefing() -> tuple[str, list]:
    """Gera o discurso e as janelinhas do vídeo adaptadas para o seu dia em Anápolis"""
    speech_text = (
        "Bom dia, senhor. Só um instante enquanto confirmo sua identidade. "
        "Revisei o que já está consolidado desde ontem e não há desvios críticos. "
        "Em Anápolis, a temperatura mínima é de 20 graus e a máxima alcança os 31 graus, com céu aberto. "
        "Sua agenda está focada em desenvolvimento e engenharia. "
        "Na caixa postal, identifiquei 3 e-mails prioritários sobre segurança de APIs e atualizações de sistemas. "
        "Nas notícias de tecnologia, a evolução de modelos autônomos reforça a necessidade de auditoria rigorosa de código. "
        "Hoje, senhor, mantenha o foco no essencial."
    )
    cards = [
        {"badge": "PREVISÃO: CLIMA", "title": "Anápolis, GO • 26°C", "desc": "Mín: 20°C | Máx: 31°C • Céu limpo, sem chuva"},
        {"badge": "AGENDA: HOJE", "title": "Foco em Engenharia", "desc": "Desenvolvimento de APIs e refinamento do Jarvis"},
        {"badge": "MENSAGENS: E-MAIL", "title": "3 Itens Prioritários", "desc": "Avisos de atualização de serviços e rotinas de segurança"},
        {"badge": "NEWS: TECNOLOGIA & IA", "title": "Modelos Autônomos", "desc": "Novos frameworks locais e segurança cibernética"},
        {"badge": "DIRETRIZ MATINAL", "title": "Foco Estratégico", "desc": "Hoje, senhor, mantenha o foco no essencial."}
    ]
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
        print(f"[Gemini 2.5]: {e}")
        try:
            response = client.models.generate_content(
                model='gemini-3-flash-preview',
                contents=user_prompt,
                config={'system_instruction': SYSTEM_PROMPT}
            )
            return response.text
        except Exception as e2:
            print(f"[Gemini 3]: {e2}")
            return None

def ask_groq(user_prompt: str) -> str:
    if not groq_key: return None
    try:
        from groq import Groq
        client = Groq(api_key=groq_key.strip())
        # Usa os modelos ativos e rápidos da Groq
        for mod in ["llama-3.1-8b-instant", "llama-3.2-3b-preview", "gemma2-9b-it"]:
            try:
                comp = client.chat.completions.create(
                    model=mod,
                    messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
                    max_tokens=220
                )
                return comp.choices[0].message.content
            except Exception:
                continue
    except Exception as e:
        print(f"[Groq]: {e}")
    return None

async def ask_ai(user_prompt: str) -> tuple[str, list]:
    prompt_lower = user_prompt.lower()

    if any(k in prompt_lower for k in ["bom dia", "briefing", "morning"]):
        return generate_morning_briefing()

    # Roteamento inteligente com fallback duplo
    res = ask_gemini(user_prompt)
    if not res:
        res = ask_groq(user_prompt)

    if res:
        # Cria uma janelinha holográfica central para a resposta
        short_title = user_prompt.title()[:35]
        cards = [{"badge": "ANÁLISE DE SISTEMA", "title": short_title, "desc": res[:180] + "..."}]
        return res, cards

    return "Senhor, verifiquei que a rede neural está operando em contingência.", []

# Voz grave e solene idêntica à dublagem de cinema do vídeo
async def generate_speech_base64(text: str) -> str:
    try:
        clean = text.replace("**", "").replace("*", "").replace("#", "")
        # Modulação cinematográfica grave
        communicate = edge_tts.Communicate(clean, voice="pt-BR-AntonioNeural", pitch="-4Hz", rate="-3%")
        audio_bytes = b""
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_bytes += chunk["data"]
        return base64.b64encode(audio_bytes).decode("utf-8")
    except Exception as e:
        print(f"[TTS]: {e}")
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
    
    welcome_text = "Sistemas online. Interface holográfica e núcleo preditivo prontos, senhor."
    welcome_audio = await generate_speech_base64(welcome_text)

    await websocket.send_json({
        "sender": "JARVIS",
        "text": welcome_text,
        "audio": welcome_audio,
        "cards": []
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