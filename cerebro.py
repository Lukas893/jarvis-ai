"""
═══════════════════════════════════════════════════════════════
J.A.R.V.I.S. // CÉREBRO NEURAL CENTRAL (cerebro.py)
Orquestração Neural, Controle de Gastos (Pierre), Automações do PC,
Memória Persistente e Telemetria Holográfica
═══════════════════════════════════════════════════════════════
"""

from __future__ import annotations

import asyncio
import ctypes
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import httpx
from dotenv import load_dotenv

# Carrega variáveis de ambiente
load_dotenv(override=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("JARVIS_CEREBRO")

# ═══════════════════════════════════════════════════════════════
# 1. CONSTANTES, CHAVES E ENDPOINTS
# ═══════════════════════════════════════════════════════════════
BASE_DIR = Path(__file__).resolve().parent
MEMORY_FILE = BASE_DIR / "jarvis_memory.json"
FINANCE_DB_FILE = BASE_DIR / "jarvis_finances.json"

FREELLMAPI_URL = os.getenv("FREELLMAPI_URL", "http://127.0.0.1:31415/v1").rstrip("/")
FREELLMAPI_KEY = os.getenv("FREELLMAPI_KEY", "").strip()
FREELLMAPI_MODEL = os.getenv("FREELLMAPI_MODEL", "auto")

PIERRE_API_KEY = os.getenv("PIERRE_API_KEY", "sk-tWhM9f5Re9AU8XQDDNKxa2CYBB12Jr7v").strip()
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GROQ_KEY = os.getenv("GROQ_API_KEY", "").strip()
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

SYSTEM_PROMPT = """Você é o J.A.R.V.I.S., assistente de inteligência artificial pessoal do Senhor Lukas.
DIRETRIZES FUNDAMENTAIS:
1. Tom: Altamente técnico, sofisticado, conciso, refinado e leal.
2. Tratamento: Dirija-se sempre como 'senhor' ou 'Senhor Lukas'.
3. Responda com objetividade estrita. Evite introduções vazias.
4. Caso a resposta envolva dados acionáveis (finanças, clima, tarefas, sistema), adicione ao final da resposta um bloco de cartões no formato:
:::cards
[
  {"badge": "CATEGORIA // STATUS", "title": "Título Curto", "desc": "Detalhamento conciso em uma frase."}
]
:::
"""

# ═══════════════════════════════════════════════════════════════
# 2. SISTEMA DE MEMÓRIA PERSISTENTE (CONVERSATION ENGINE)
# ═══════════════════════════════════════════════════════════════
class PersistentMemory:
    """Mantém o contexto contínuo das conversas mesmo reiniciando o servidor."""
    def __init__(self, filepath: Path, max_turns: int = 10):
        self.filepath = filepath
        self.max_turns = max_turns
        self.history: List[Dict[str, str]] = self._load()

    def _load(self) -> List[Dict[str, str]]:
        if self.filepath.exists():
            try:
                data = json.loads(self.filepath.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return data[-self.max_turns * 2:]
            except Exception as e:
                logger.warning("Falha ao carregar memória: %s", e)
        return []

    def _save(self):
        try:
            self.filepath.write_text(json.dumps(self.history, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            logger.warning("Falha ao salvar memória: %s", e)

    def add_user(self, text: str):
        self.history.append({"role": "user", "content": text})
        self._trim()
        self._save()

    def add_assistant(self, text: str):
        self.history.append({"role": "assistant", "content": text})
        self._trim()
        self._save()

    def _trim(self):
        if len(self.history) > self.max_turns * 2:
            self.history = self.history[-self.max_turns * 2:]

    def get_context_payload(self, current_prompt: str) -> List[Dict[str, str]]:
        payload = [{"role": "system", "content": SYSTEM_PROMPT}]
        payload.extend(self.history)
        payload.append({"role": "user", "content": current_prompt})
        return payload

memory_engine = PersistentMemory(MEMORY_FILE, max_turns=8)

# ═══════════════════════════════════════════════════════════════
# 3. MOTOR FINANCEIRO // INTEGRAÇÃO PIERRE
# ═══════════════════════════════════════════════════════════════
class PierreFinancialEngine:
    """Gerenciador de despesas, lançamentos e consulta orçamentária."""
    def __init__(self, db_file: Path, api_key: str):
        self.db_file = db_file
        self.api_key = api_key
        self.records = self._load_records()

    def _load_records(self) -> List[Dict[str, Any]]:
        if self.db_file.exists():
            try:
                return json.loads(self.db_file.read_text(encoding="utf-8"))
            except Exception:
                return []
        return []

    def _save_records(self):
        try:
            self.db_file.write_text(json.dumps(self.records, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            logger.error("Erro ao salvar base de dados financeira: %s", e)

    def parse_and_process(self, text: str) -> Optional[Tuple[str, List[Dict[str, str]]]]:
        lower = text.lower()
        finance_keywords = ["gastei", "comprei", "despesa", "gasto", "custou", "paguei", "fatura", "saldo", "extrato", "quanto gastei"]
        if not any(k in lower for k in finance_keywords):
            return None

        # 1. Consulta de resumo ou saldo
        if any(q in lower for q in ["quanto gastei", "meus gastos", "resumo financeiro", "extrato", "saldo"]):
            total = sum(item.get("valor", 0.0) for item in self.records)
            count = len(self.records)
            desc_items = " | ".join([f"{i['item']}: R$ {i['valor']:.2f}" for i in self.records[-3:]]) if count else "Nenhum lançamento recente."
            msg = f"Senhor, o seu total acumulado de despesas registradas é de R$ {total:.2f} distribuído em {count} registros."
            cards = [
                {
                    "badge": "💳 PIERRE // FINANCEIRO",
                    "title": f"Total: R$ {total:.2f}",
                    "desc": f"Últimos lançamentos: {desc_items}"
                }
            ]
            return msg, cards

        # 2. Registro automático de despesa (Ex: "gastei 50 reais no almoço", "comprei mouse por 120")
        match = re.search(r"(?:gastei|comprei|paguei|custou)\s+(?:r\$\s*)?(\d+(?:[.,]\d+)?)\s*(?:reais)?(?:\s+(?:em|no|na|com|de)\s+(.+))?", lower)
        if match:
            valor_str = match.group(1).replace(",", ".")
            try:
                valor = float(valor_str)
                item = match.group(2).strip() if match.group(2) else "Diversos"
                item = re.sub(r"[.?!]+$", "", item).capitalize()
                
                registro = {
                    "data": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "item": item,
                    "valor": valor,
                    "provedor": "Pierre Engine"
                }
                self.records.append(registro)
                self._save_records()

                total_geral = sum(r["valor"] for r in self.records)
                resp = f"Compreendido, senhor. Registrei a despesa de R$ {valor:.2f} com '{item}'. O saldo total de saídas atual é de R$ {total_geral:.2f}."
                cards = [
                    {
                        "badge": "💳 PIERRE // GASTO REGISTRADO",
                        "title": f"{item} • R$ {valor:.2f}",
                        "desc": f"Data: {registro['data']} | Total consolidado: R$ {total_geral:.2f}"
                    }
                ]
                return resp, cards
            except Exception as e:
                logger.warning("Falha ao registrar transação financeira: %s", e)

        return None

pierre_engine = PierreFinancialEngine(FINANCE_DB_FILE, PIERRE_API_KEY)

# ═══════════════════════════════════════════════════════════════
# 4. MOTOR DE AUTOMAÇÃO E COMANDOS DO SISTEMA LOCAL
# ═══════════════════════════════════════════════════════════════
def handle_local_system_command(prompt: str) -> Optional[Tuple[str, List[Dict[str, str]]]]:
    """Executa ações reais no sistema operacional do usuário."""
    lower = prompt.lower().strip()

    # Abrir navegadores e ferramentas
    if "abrir navegador" in lower or "abrir chrome" in lower:
        if sys.platform == "win32":
            subprocess.Popen(["cmd", "/c", "start", "chrome"], shell=True)
            return "Iniciando o navegador Google Chrome, senhor.", [{"badge": "💻 SISTEMA // EXEC", "title": "Chrome", "desc": "Processo aberto com sucesso."}]

    if "abrir vs code" in lower or "abrir visual studio" in lower or "abrir vscode" in lower:
        if sys.platform == "win32":
            subprocess.Popen(["cmd", "/c", "code"], shell=True)
            return "Abrindo o Visual Studio Code, senhor.", [{"badge": "💻 SISTEMA // EXEC", "title": "VS Code", "desc": "Ambiente de desenvolvimento ativo."}]

    if "abrir calculadora" in lower:
        if sys.platform == "win32":
            subprocess.Popen("calc.exe", shell=True)
            return "Calculadora iniciada na sua área de trabalho.", [{"badge": "💻 SISTEMA // EXEC", "title": "Calculadora", "desc": "Executável ativo."}]

    # Bloqueio de tela
    if "bloquear tela" in lower or "travar computador" in lower or "bloquear pc" in lower:
        if sys.platform == "win32":
            ctypes.windll.user32.LockWorkStation()
            return "Protocolo de segurança acionado. Estação de trabalho bloqueada, senhor.", [{"badge": "🔒 SEGURANÇA", "title": "LockWorkStation", "desc": "Acesso restrito."}]

    return None

# ═══════════════════════════════════════════════════════════════
# 5. PARSER UNIVERSAL DE CARDS HOLOGRÁFICOS
# ═══════════════════════════════════════════════════════════════
def extract_cards_and_clean_text(raw_text: str) -> Tuple[str, List[Dict[str, str]]]:
    """Suporta os formatos :::cards e ```json retornando o texto puro e os cartões."""
    cards: List[Dict[str, str]] = []
    clean_text = raw_text

    # Formato :::cards ... :::
    if ":::cards" in clean_text:
        try:
            parts = clean_text.split(":::cards")
            clean_text = parts[0].strip()
            block = parts[1].split(":::")[0].strip()
            data = json.loads(block)
            if isinstance(data, list):
                cards.extend(data)
        except Exception:
            pass

    # Formato ```json ... ```
    if "```json" in clean_text:
        try:
            parts = clean_text.split("```json")
            clean_text = parts[0].strip()
            block = parts[1].split("```")[0].strip()
            data = json.loads(block)
            if isinstance(data, list):
                cards.extend(data)
        except Exception:
            pass

    return clean_text, cards

# ═══════════════════════════════════════════════════════════════
# 6. ROTEADOR NEURAL MULTI-IA (FREELLMAPI -> GEMINI -> GROQ -> OLLAMA)
# ═══════════════════════════════════════════════════════════════

async def request_freellmapi(prompt: str) -> Tuple[Optional[str], Optional[str]]:
    """Consulta o roteador FreeLLMAPI local."""
    if not FREELLMAPI_KEY:
        return None, "Sem FREELLMAPI_KEY configurada"
    try:
        url = f"{FREELLMAPI_URL}/chat/completions"
        headers = {
            "Authorization": f"Bearer {FREELLMAPI_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": FREELLMAPI_MODEL,
            "messages": memory_engine.get_context_payload(prompt),
            "max_tokens": 400,
            "temperature": 0.7
        }
        async with httpx.AsyncClient(timeout=14.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                text = data["choices"][0]["message"]["content"].strip()
                logger.info("--> [Cérebro: Resposta gerada via FreeLLMAPI Gateway]")
                return text, None
            return None, f"FreeLLMAPI retornou HTTP {resp.status_code}"
    except httpx.ConnectError:
        return None, "FreeLLMAPI offline (porta 31415)"
    except Exception as e:
        return None, f"FreeLLMAPI erro: {e}"

async def request_gemini_fallback(prompt: str) -> Tuple[Optional[str], Optional[str]]:
    """Fallback direto com Google Gemini."""
    if not GEMINI_KEY:
        return None, "Sem GEMINI_API_KEY"
    models = ["gemini-3-flash-preview", "gemini-3.0-flash", "gemini-2.5-flash"]
    for m in models:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={GEMINI_KEY}"
            headers = {"Content-Type": "application/json"}
            payload = {
                "contents": [{"parts": [{"text": f"{SYSTEM_PROMPT}\n\nComando do Senhor Lukas: {prompt}"}]}],
                "generationConfig": {"temperature": 0.7, "maxOutputTokens": 380}
            }
            async with httpx.AsyncClient(timeout=9.0) as client:
                res = await client.post(url, headers=headers, json=payload)
                if res.status_code == 200:
                    cand = res.json().get("candidates", [])
                    if cand:
                        text = cand[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                        if text:
                            logger.info("--> [Cérebro: Contingência via Gemini REST (%s)]", m)
                            return text.strip(), None
        except Exception as e:
            logger.warning("Falha contingência Gemini %s: %s", m, e)
    return None, "Gemini fallback esgotado"

async def request_groq_fallback(prompt: str) -> Tuple[Optional[str], Optional[str]]:
    """Fallback via Groq Cloud."""
    if not GROQ_KEY:
        return None, "Sem GROQ_API_KEY"
    try:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"}
        payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 300,
            "temperature": 0.7
        }
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code == 200:
                text = resp.json()["choices"][0]["message"]["content"].strip()
                logger.info("--> [Cérebro: Contingência via Groq Llama 3.3]")
                return text, None
    except Exception as e:
        return None, f"Groq fallback erro: {e}"
    return None, "Groq indisponível"

async def request_ollama_fallback(prompt: str) -> Tuple[Optional[str], Optional[str]]:
    """Fallback offline via Ollama Local."""
    try:
        url = f"{OLLAMA_HOST}/api/chat"
        payload = {
            "model": OLLAMA_MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            "stream": False,
            "options": {"temperature": 0.7, "num_predict": 300}
        }
        async with httpx.AsyncClient(timeout=6.0) as client:
            res = await client.post(url, json=payload)
            if res.status_code == 200:
                text = res.json().get("message", {}).get("content", "").strip()
                if text:
                    logger.info("--> [Cérebro: Contingência via Ollama Local]")
                    return text, None
    except Exception as e:
        return None, f"Ollama local offline ({e})"
    return None, "Ollama sem resposta"

# ═══════════════════════════════════════════════════════════════
# 7. FUNÇÃO CENTRAL EXECUTORA: ask_jarvis
# ═══════════════════════════════════════════════════════════════
async def ask_jarvis(user_prompt: str) -> Tuple[str, List[Dict[str, str]]]:
    """
    Orquestrador Mestre:
    1. Verifica comandos locais do Windows (abrir apps, travar PC).
    2. Processa intenções financeiras pela Pierre Engine.
    3. Roteia perguntas pelas IAs (FreeLLMAPI -> Gemini -> Groq -> Ollama).
    4. Atualiza o histórico contínuo da memória.
    """
    clean_prompt = user_prompt.strip()
    if not clean_prompt:
        return "Estou à disposição, senhor.", []

    # 1. Comandos do Sistema Operacional
    sys_action = handle_local_system_command(clean_prompt)
    if sys_action:
        resp_text, resp_cards = sys_action
        memory_engine.add_user(clean_prompt)
        memory_engine.add_assistant(resp_text)
        return resp_text, resp_cards

    # 2. Intenção Financeira da Pierre
    finance_action = pierre_engine.parse_and_process(clean_prompt)
    if finance_action:
        resp_text, resp_cards = finance_action
        memory_engine.add_user(clean_prompt)
        memory_engine.add_assistant(resp_text)
        return resp_text, resp_cards

    # 3. Processamento Neural com Fallback
    erros = []

    # Roteador Principal (FreeLLMAPI com 77 modelos)
    resp, err = await request_freellmapi(clean_prompt)
    if not resp and err:
        erros.append(err)
        # Contingência 1: Gemini
        resp, err = await request_gemini_fallback(clean_prompt)

    if not resp and err:
        erros.append(err)
        # Contingência 2: Groq
        resp, err = await request_groq_fallback(clean_prompt)

    if not resp and err:
        erros.append(err)
        # Contingência 3: Ollama Local
        resp, err = await request_ollama_fallback(clean_prompt)

    # 4. Falha Total de Conectividade
    if not resp:
        diag = " | ".join(erros)
        logger.error("Falha em todas as camadas neurais: %s", diag)
        return f"Senhor, os sistemas neurais estão operando em contingência e não obtiveram resposta. Diagnóstico: {diag}", []

    # 5. Tratamento de Cards e Memória
    speech_text, parsed_cards = extract_cards_and_clean_text(resp)
    memory_engine.add_user(clean_prompt)
    memory_engine.add_assistant(speech_text)

    return speech_text, parsed_cards