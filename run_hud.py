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

app = FastAPI(title="J.A.R.V.I.S. // Stark Tech Multi-AI HUD")

hud_path = os.path.join(os.path.dirname(__file__), "hud")
app.mount("/static", StaticFiles(directory=hud_path), name="static")

# System Prompt no padrão de Curador Executivo e Mentor Sênior
SYSTEM_PROMPT = """
Você é o J.A.R.V.I.S., assistente pessoal de inteligência e engenharia de alto nível, inspirado no assistente do Homem de Ferro.
Diretrizes:
1. Personalidade: A maioria dos sistemas apenas responde comandos; você antecipa cenários. Seja cortês, analítico e seguro, tratando o usuário cordialmente por 'senhor'.
2. Respostas em Áudio: Seja direto, claro e sintetizado. Como suas respostas serão faladas em áudio pelas caixas de som ou celular, evite tabelas e markdown pesado.
3. Habilidades Técnicas: Engenharia de software sênior (Node.js, Express, C, SQL, MongoDB) e cibersegurança (OWASP Top 10).
"""

def generate_morning_briefing() -> tuple[str, list]:
    """Gera o discurso falado e os cards visuais dinâmicos do vídeo adaptados para Anápolis-GO"""
    speech_text = (
        "Bom dia, senhor. Revisei os sistemas consolidados desde ontem e o ambiente está estável. "
        "Em Anápolis, a temperatura varia entre 20 e 31 graus, com tempo aberto e sem previsão de chuva para suas atividades. "
        "Sua agenda de hoje está focada em desenvolvimento. Na caixa postal, 3 mensagens demandam atenção sobre atualizações de projetos e segurança de APIs. "
        "Nas notícias de tecnologia, novos modelos de inteligência artificial reforçam a necessidade de auditoria contínua em código. "
        "Hoje, senhor, mantenha o foco no essencial."
    )
    cards = [
        {"badge": "ASSUNTO: CLIMA", "title": "Anápolis, GO • 26°C", "desc": "Mín: 20°C | Máx: 31°C • Céu limpo, 12% umidade"},
        {"badge": "AGENDA: HOJE", "title": "Foco em Engenharia", "desc": "Sem reuniões pendentes. Desenvolvimento de APIs e Jarvis ativo"},
        {"badge": "MENSAGENS: E-MAIL", "title": "3 Itens Prioritários", "desc": "Avisos de atualização de serviços e rotinas de segurança"},
        {"badge": "NEWS: TECNOLOGIA & IA", "title": "Modelos Autônomos", "desc": "Avanço no suporte a agentes locais e segurança de dados"},
        {"badge": "DIRETRIZ MATINAL", "title": "Foco Estratégico", "desc": "Hoje, senhor, mantenha o foco no essencial."}
    ]
    return speech_text, cards

def call_gemini(user_prompt: str) -> str:
    try:
        from google import genai
        client = genai.Client(api_key=gemini_key.strip())
        response = client.models.generate_content(
            model='gemini-3-flash-preview',
            contents=user_prompt,
            config={'system_instruction': SYSTEM_PROMPT}
        )
        return response.text
    except Exception as e:
        print(f"[Gemini]: {e}")
        return None

def call_groq(user_prompt: str) -> str:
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
        return completion.choices[0].message.content
    except Exception as e:
        print(f"[Groq]: {e}")
        return None

async def ask_ai(user_prompt: str) -> tuple[str, list]:
    prompt_lower = user_prompt.lower()

    # Gatilho especial do vídeo: "Bom dia"
    if "bom dia" in prompt_lower or "morning" in prompt_lower or "briefing" in prompt_lower:
        return generate_morning_briefing()

    # Roteamento padrão de IAs
    if gemini_key:
        res = call_gemini(user_prompt)
        if res: return res, []
    if groq_key:
        res = call_groq(user_prompt)
        if res: return res, []

    return "Senhor, todos os sistemas operacionais estão ativos e aguardando suas ordens.", []

# Síntese com a voz grave e pausada do vídeo
async def generate_speech_base64(text: str) -> str:
    try:
        clean_text = text.replace("**", "").replace("*", "").replace("#", "")
        # Modulação grave e solene inspirada na dublagem clássica
        communicate = edge_tts.Communicate(clean_text, voice="pt-BR-AntonioNeural", pitch="-3Hz", rate="-4%")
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
    
    welcome_text = "Sistemas online. Núcleo neural calibrado em alta performance. Às suas ordens, senhor."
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
            reply_text, cards = await ask_ai(user_text)
            print(f"[Resposta]: {reply_text[:60]}...")
            
            reply_audio = await generate_speech_base64(reply_text)
            await websocket.send_json({
                "sender": "JARVIS",
                "text": reply_text,
                "cards": cards,
                "audio": reply_audio,
                "state": "SPEAKING"
            })
        except (WebSocketDisconnect, RuntimeError):
            break
        except Exception:
            break

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 7777))
    uvicorn.run("run_hud:app", host="0.0.0.0", port=port, reload=False)