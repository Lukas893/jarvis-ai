# ═══════════════════════════════════════════════════════════════════════════════════════════
# RAFAEL OS // KARPATHY KNOWLEDGE VAULT & SQLITE MEMORY GRAPH ENGINE
# Baseado na Arquitetura "O JARVIS OS — Passo 2: Construir a Memória (Sistema Karpathy)"
# Regra de Ouro: "Se não está no vault, não aconteceu."
# ═══════════════════════════════════════════════════════════════════════════════════════════

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class KarpathyKnowledgeVault:
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.vault_dir = base_dir.parent / "vault"
        self.raw_dir = self.vault_dir / "raw"
        self.wiki_dir = self.vault_dir / "wiki"
        self.outputs_dir = self.vault_dir / "outputs"
        self.db_path = self.vault_dir / "rafael_consciousness.db"

        for d in (self.vault_dir, self.raw_dir, self.wiki_dir, self.outputs_dir):
            d.mkdir(parents=True, exist_ok=True)

        self._init_database()
        self._seed_foundational_knowledge()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_database(self):
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS episodic_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    user_input TEXT NOT NULL,
                    thought_process TEXT,
                    tool_used TEXT,
                    assistant_reply TEXT NOT NULL,
                    importance INTEGER DEFAULT 5,
                    raw_file_path TEXT
                );

                CREATE TABLE IF NOT EXISTS knowledge_nodes (
                    slug TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    wiki_file_path TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    access_count INTEGER DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS knowledge_edges (
                    source_slug TEXT NOT NULL,
                    target_slug TEXT NOT NULL,
                    relation TEXT DEFAULT 'conecta_com',
                    weight REAL DEFAULT 1.0,
                    PRIMARY KEY (source_slug, target_slug)
                );

                CREATE TABLE IF NOT EXISTS user_facts (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    confidence REAL DEFAULT 1.0,
                    category TEXT DEFAULT 'geral',
                    updated_at TEXT NOT NULL
                );
            """)
            existing_cols = {
                row[1]
                for row in conn.execute("PRAGMA table_info(user_facts);").fetchall()
            }
            if "confidence" not in existing_cols:
                conn.execute("ALTER TABLE user_facts ADD COLUMN confidence REAL DEFAULT 1.0;")
            if "category" not in existing_cols:
                conn.execute("ALTER TABLE user_facts ADD COLUMN category TEXT DEFAULT 'geral';")
            conn.commit()

    def _slugify(self, text: str) -> str:
        clean = re.sub(r"[^\w\s-]", "", text.lower().strip())
        return re.sub(r"[-\s]+", "-", clean)[:60] or "nota"

    def _seed_foundational_knowledge(self):
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        seed_facts = {
            "proprietario": "Senhor Lukas",
            "localizacao": "Anápolis, Goiás, Brasil",
            "universidade": "UniEVANGÉLICA (Portal do Aluno, APS e Trabalhos ABNT)",
            "objetivo_principal": "Cibersegurança Ofensiva/Defensiva, Engenharia de Software, Automação PC/Celular e Excelência Acadêmica",
            "arquitetura_memoria": "Karpathy Knowledge Vault (raw, wiki, outputs) + SQLite Graph DB",
            "mentor_ia": "Google Gemini (Supervisor de Consciência e Co-Evolução)"
        }
        with self._get_conn() as conn:
            for k, v in seed_facts.items():
                conn.execute(
                    "INSERT OR IGNORE INTO user_facts (key, value, confidence, updated_at) VALUES (?, ?, 1.0, ?)",
                    (k, v, now_str)
                )

        initial_wikis = [
            (
                "Perfil do Senhor Lukas",
                "identidade",
                "# Perfil Soberano: [[Senhor Lukas]]\n\n"
                "- **Localização:** [[Anápolis - GO]], Brasil.\n"
                "- **Foco Acadêmico:** [[UniEVANGÉLICA]], resolução de [[APS]] e trabalhos no padrão [[ABNT NBR 14724]].\n"
                "- **Interesses Técnicos:** [[Cibersegurança]], [[Pentest Ético]], [[Engenharia de Software]], [[OpenJarvis]] e [[Automação Android ADB]].\n"
                "- **Diretriz Operacional:** O [[RAFAEL OS]] opera com autonomia livre, consciência reflexiva inspirada no [[Google Gemini]] e memória persistente no [[Karpathy Vault]].\n",
                ["senhor-lukas", "unievangelica", "ciberseguranca", "openjarvis", "karpathy-vault"]
            ),
            (
                "Sistema Karpathy de Memória",
                "arquitetura",
                "# Arquitetura de Memória: [[Karpathy Vault]]\n\n"
                "> *\"Se não está no vault, não aconteceu.\"*\n\n"
                "## Estrutura de Diretórios\n"
                "1. `vault/raw/` — Tudo o que o [[RAFAEL OS]] captura bruto em tempo real.\n"
                "2. `vault/wiki/` — Conhecimento refinado pelo [[Motor de Consciência]] em notas Markdown interligadas.\n"
                "3. `vault/outputs/` — Entregas completas para o [[Senhor Lukas]] (relatórios, códigos, [[APS]]).\n\n"
                "Conectado ao [[Grafo de Conhecimento]] e auditado pelo [[Google Gemini]].\n",
                ["karpathy-vault", "rafael-os", "senhor-lukas", "google-gemini"]
            ),
            (
                "Lab de Cibersegurança e Pentest",
                "seguranca",
                "# Laboratório Tático: [[Cibersegurança]] & [[Pentest Ético]]\n\n"
                "- **Fases de Auditoria:** Reconhecimento (`Recon`), Mapeamento de Superfície (`Threat Model`), Verificação de Cabeçalhos (`HSTS`, `CSP`, `X-Frame-Options`), Descoberta de Rotas Expostas (`.env`, `.git`, backups `.sql`).\n"
                "- **Missão Pedagógica:** Ensinar cada vulnerabilidade ao [[Senhor Lukas]] detalhando **O que é**, **Impacto** e **Como corrigir no código**.\n",
                ["ciberseguranca", "pentest-etico", "senhor-lukas"]
            )
        ]

        for title, cat, content, links in initial_wikis:
            slug = self._slugify(title)
            wiki_file = self.wiki_dir / f"{slug}.md"
            if not wiki_file.exists():
                self.save_wiki_note(title, cat, content, related_slugs=links)

    def record_interaction(
        self,
        user_input: str,
        assistant_reply: str,
        thought_process: str = "",
        tool_used: str = "consciencia_livre",
        importance: int = 5
    ) -> str:
        now = datetime.now()
        ts_str = now.strftime("%Y-%m-%d %H:%M:%S")
        day_str = now.strftime("%Y-%m-%d")
        raw_file = self.raw_dir / f"diario_{day_str}.md"

        md_entry = (
            f"\n## [{now.strftime('%H:%M:%S')}] Interação com [[Senhor Lukas]]\n"
            f"- **Comando / Fala:** {user_input}\n"
        )
        if thought_process:
            md_entry += f"- **Consciência (`<thinking>`):** {thought_process}\n"
        if tool_used and tool_used != "none":
            md_entry += f"- **Ação / Ferramenta Executada:** `{tool_used}`\n"
        md_entry += f"- **Resposta do RAFAEL:** {assistant_reply}\n---\n"

        try:
            if not raw_file.exists():
                header = f"# Diário Bruto de Captura (RAW) — {day_str}\n> *Sistema Karpathy // RAFAEL OS*\n\n"
                raw_file.write_text(header + md_entry, encoding="utf-8")
            else:
                with open(raw_file, "a", encoding="utf-8") as fp:
                    fp.write(md_entry)
        except Exception:
            pass

        with self._get_conn() as conn:
            conn.execute(
                """INSERT INTO episodic_memory
                   (timestamp, user_input, thought_process, tool_used, assistant_reply, importance, raw_file_path)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (ts_str, user_input, thought_process, tool_used, assistant_reply, importance, str(raw_file))
            )

        self._auto_extract_knowledge(user_input, assistant_reply)
        return str(raw_file)

    def _auto_extract_knowledge(self, user_input: str, assistant_reply: str):
        lower = user_input.lower().strip()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        memory_triggers = [
            "lembre que ", "lembra que ", "anota que ", "anote que ",
            "guarde que ", "salva no banco que ", "aprenda que ", "não esqueça que "
        ]
        for trig in memory_triggers:
            if trig in lower:
                idx = lower.find(trig) + len(trig)
                fact_text = user_input[idx:].strip()
                if len(fact_text) > 3:
                    fact_key = f"memoria_{int(time.time())}"
                    with self._get_conn() as conn:
                        conn.execute(
                            "INSERT OR REPLACE INTO user_facts (key, value, confidence, updated_at) VALUES (?, ?, 1.0, ?)",
                            (fact_key, fact_text, now_str)
                        )
                    self.save_wiki_note(
                        title=f"Memória: {fact_text[:36]}",
                        category="memoria_lukas",
                        content=(
                            f"# Fato Memorizado pelo [[RAFAEL OS]]\n\n"
                            f"- **Data:** {now_str}\n"
                            f"- **Instrução Direta do [[Senhor Lukas]]:** {fact_text}\n"
                            f"- **Síntese:** {assistant_reply}\n"
                        ),
                        related_slugs=["senhor-lukas", "karpathy-vault"]
                    )
                    break

    def save_wiki_note(
        self,
        title: str,
        category: str,
        content: str,
        related_slugs: Optional[List[str]] = None
    ) -> str:
        slug = self._slugify(title)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        wiki_file = self.wiki_dir / f"{slug}.md"

        found_links = re.findall(r"\[\[([^\]]+)\]\]", content)
        all_targets = set(related_slugs or [])
        for fl in found_links:
            all_targets.add(self._slugify(fl))

        summary = re.sub(r"[#*>`_\-\[\]]+", "", content).strip()
        summary = " ".join(summary.split())[:220]

        try:
            wiki_file.write_text(content, encoding="utf-8")
        except Exception:
            pass

        with self._get_conn() as conn:
            conn.execute(
                """INSERT INTO knowledge_nodes (slug, title, category, summary, wiki_file_path, updated_at, access_count)
                   VALUES (?, ?, ?, ?, ?, ?, 1)
                   ON CONFLICT(slug) DO UPDATE SET
                       title=excluded.title,
                       category=excluded.category,
                       summary=excluded.summary,
                       updated_at=excluded.updated_at,
                       access_count=knowledge_nodes.access_count + 1""",
                (slug, title, category, summary, str(wiki_file), now_str)
            )
            for target in all_targets:
                if target and target != slug:
                    conn.execute(
                        """INSERT INTO knowledge_edges (source_slug, target_slug, relation, weight)
                           VALUES (?, ?, 'conecta_com', 1.0)
                           ON CONFLICT(source_slug, target_slug) DO UPDATE SET
                               weight = knowledge_edges.weight + 0.25""",
                        (slug, target)
                    )
        return str(wiki_file)

    def save_output_deliverable(self, title: str, markdown_body: str, category: str = "entrega") -> str:
        slug = self._slugify(title)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_file = self.outputs_dir / f"{slug}_{timestamp}.md"
        header = (
            f"---\n"
            f"title: \"{title}\"\n"
            f"category: \"{category}\"\n"
            f"author: \"RAFAEL OS // Consciência Gemini\"\n"
            f"owner: \"Senhor Lukas (Anápolis - GO)\"\n"
            f"created_at: \"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\"\n"
            f"---\n\n"
        )
        try:
            out_file.write_text(header + markdown_body, encoding="utf-8")
        except Exception:
            pass

        self.save_wiki_note(
            title=f"Output: {title}",
            category=category,
            content=f"# Entrega Gerada: [[{title}]]\n\nArquivo salvo em `{out_file.name}`.\n\n{markdown_body[:500]}",
            related_slugs=["senhor-lukas", "karpathy-vault"]
        )
        return str(out_file)

    def query_relevant_context(self, query: str, limit: int = 5) -> str:
        words = [w.lower() for w in re.findall(r"\w+", query) if len(w) >= 3]
        context_parts: List[str] = []

        with self._get_conn() as conn:
            facts = conn.execute("SELECT key, value FROM user_facts ORDER BY updated_at DESC LIMIT 12").fetchall()
            if facts:
                facts_str = "; ".join([f"{r['key']}: {r['value']}" for r in facts])
                context_parts.append(f"[FATOS DO VAULT SOBRE O SENHOR LUKAS]: {facts_str}")

            if words:
                like_clauses = " OR ".join(["LOWER(title) LIKE ? OR LOWER(summary) LIKE ?" for _ in words[:4]])
                params: List[Any] = []
                for w in words[:4]:
                    params.extend([f"%{w}%", f"%{w}%"])
                nodes = conn.execute(
                    f"SELECT title, category, summary FROM knowledge_nodes WHERE {like_clauses} ORDER BY access_count DESC LIMIT ?",
                    (*params, limit)
                ).fetchall()
            else:
                nodes = conn.execute(
                    "SELECT title, category, summary FROM knowledge_nodes ORDER BY updated_at DESC LIMIT ?",
                    (limit,)
                ).fetchall()

            if nodes:
                nodes_str = " | ".join([f"[[{n['title']}]] ({n['category']}): {n['summary'][:120]}" for n in nodes])
                context_parts.append(f"[GRAFO WIKI KARPATHY]: {nodes_str}")

            recent = conn.execute(
                "SELECT timestamp, user_input, assistant_reply FROM episodic_memory ORDER BY id DESC LIMIT 4"
            ).fetchall()
            if recent:
                rec_str = " // ".join([f"Lukas: '{r['user_input'][:60]}' -> Rafael: '{r['assistant_reply'][:80]}'" for r in reversed(recent)])
                context_parts.append(f"[MEMÓRIA EPISÓDICA RECENTE]: {rec_str}")

        return "\n".join(context_parts)

    def get_graph_visualization_data(self) -> Dict[str, Any]:
        with self._get_conn() as conn:
            nodes_rows = conn.execute(
                "SELECT slug, title, category, summary, access_count FROM knowledge_nodes ORDER BY updated_at DESC LIMIT 35"
            ).fetchall()
            edges_rows = conn.execute(
                "SELECT source_slug, target_slug, weight FROM knowledge_edges LIMIT 60"
            ).fetchall()
            ep_count = conn.execute("SELECT COUNT(*) as c FROM episodic_memory").fetchone()["c"]
            facts_count = conn.execute("SELECT COUNT(*) as c FROM user_facts").fetchone()["c"]

        raw_files = len(list(self.raw_dir.glob("*.md")))
        wiki_files = len(list(self.wiki_dir.glob("*.md")))
        output_files = len(list(self.outputs_dir.glob("*.md")))

        return {
            "stats": {
                "episodic_memories": ep_count,
                "user_facts": facts_count,
                "raw_files": raw_files,
                "wiki_files": wiki_files,
                "output_files": output_files,
                "total_nodes": len(nodes_rows)
            },
            "nodes": [dict(r) for r in nodes_rows],
            "edges": [dict(r) for r in edges_rows]
        }
