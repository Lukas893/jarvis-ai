"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // PERSISTENT 5-LAYER MEMORY MANAGER + HIERARCHICAL FTS5 (FASE 3)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa a Seção 4 do PDF Mestre + Diretriz de Contexto Hierárquico:
  - Unificação sem perda dos 4 bancos legados:
      1. vault/rafael_consciousness.db (user_facts)
      2. vault/knowledge_graph.db      (autonomous_discoveries)
      3. vault/karpathy_graph_db.json  (episodic_memory, knowledge_nodes, knowledge_edges, user_facts)
      4. server/jarvis_memory.json     (short-term history)
  - 5 Camadas Persistentes em SQLite + FTS5 (vault/jarvis_memory.db):
      1. Memória de Trabalho (working_memory)
      2. Memória Episódica   (episodic_memory)
      3. Memória Semântica   (semantic_memory + semantic_edges + semantic_history)
      4. Memória de Projetos (project_memory)
      5. Memória de Preferências (preference_memory)
  - Organização Hierárquica por URI (jarvis://resources/projects/*, jarvis://user/preferences/*,
    jarvis://user/facts/*, jarvis://agent/episodes/*, jarvis://agent/skills/*, jarvis://working/tasks/*)
    com níveis progressivos de profundidade L0 (resumo 1 linha), L1 (visão geral) e L2 (detalhe completo).
  - Detecção de contradições sem sobrescrita silenciosa (tabela memory_conflicts).
  - Deduplicação, sumarização de sessões longas, esquecimento (forget), correção e exportação.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import re
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple


class MemoryManager:
    """
    Motor de memória persistente em 5 camadas com indexação SQLite FTS5
    e árvore hierárquica de contexto (L0 / L1 / L2).
    """

    def __init__(
        self,
        db_path: Optional[Path] = None,
        project_root: Optional[Path] = None,
        auto_migrate_legacy: bool = True,
    ):
        self.project_root = (project_root or Path(__file__).resolve().parent.parent.parent).resolve()
        self.vault_dir = self.project_root / "vault"
        self.server_dir = self.project_root / "server"
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = (db_path or (self.vault_dir / "jarvis_memory.db")).resolve()
        self._fts5_enabled = False

        self._init_schema()
        if auto_migrate_legacy:
            self.migrate_all_legacy_databases()

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                -- Camada 1: Memória de Trabalho (Working Memory / Tarefas Ativas e Interrompidas)
                CREATE TABLE IF NOT EXISTS working_memory (
                    task_id TEXT PRIMARY KEY,
                    uri TEXT NOT NULL,
                    goal TEXT NOT NULL,
                    current_step INTEGER DEFAULT 1,
                    step_name TEXT DEFAULT 'OBSERVE',
                    status TEXT DEFAULT 'IN_PROGRESS',
                    plan_json TEXT DEFAULT '[]',
                    tools_invoked_json TEXT DEFAULT '[]',
                    partial_results_json TEXT DEFAULT '{}',
                    pending_items_json TEXT DEFAULT '[]',
                    retries INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                -- Camada 2: Memória Episódica (Eventos, Conversas, Decisões, Erros e Soluções)
                CREATE TABLE IF NOT EXISTS episodic_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    episode_hash TEXT UNIQUE,
                    uri TEXT NOT NULL,
                    session_id TEXT DEFAULT 'default',
                    timestamp TEXT NOT NULL,
                    event_type TEXT DEFAULT 'interaction',
                    user_input TEXT NOT NULL,
                    assistant_reply TEXT NOT NULL,
                    thought_process TEXT DEFAULT '',
                    tool_used TEXT DEFAULT 'none',
                    error_encountered TEXT DEFAULT '',
                    solution_applied TEXT DEFAULT '',
                    importance INTEGER DEFAULT 5,
                    l0_abstract TEXT DEFAULT '',
                    source_db TEXT DEFAULT 'jarvis_core'
                );

                -- Camada 3: Memória Semântica (Fatos, Conceitos, Skills, Descobertas)
                CREATE TABLE IF NOT EXISTS semantic_memory (
                    fact_key TEXT PRIMARY KEY,
                    uri TEXT NOT NULL,
                    title TEXT NOT NULL,
                    value TEXT NOT NULL,
                    category TEXT DEFAULT 'geral',
                    l0_abstract TEXT DEFAULT '',
                    l1_overview TEXT DEFAULT '',
                    l2_detail TEXT DEFAULT '',
                    source TEXT DEFAULT 'user',
                    confidence REAL DEFAULT 1.0,
                    sensitivity TEXT DEFAULT 'internal',
                    file_path TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                -- Arestas do Grafo Semântico
                CREATE TABLE IF NOT EXISTS semantic_edges (
                    source_key TEXT NOT NULL,
                    target_key TEXT NOT NULL,
                    relation TEXT DEFAULT 'relacionado_a',
                    weight REAL DEFAULT 1.0,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (source_key, target_key, relation)
                );

                -- Histórico de Versões Semânticas e Contradições Detectadas
                CREATE TABLE IF NOT EXISTS semantic_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fact_key TEXT NOT NULL,
                    old_value TEXT NOT NULL,
                    new_value TEXT NOT NULL,
                    reason TEXT DEFAULT '',
                    changed_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS memory_conflicts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fact_key TEXT NOT NULL,
                    existing_value TEXT NOT NULL,
                    proposed_value TEXT NOT NULL,
                    existing_confidence REAL DEFAULT 1.0,
                    proposed_confidence REAL DEFAULT 1.0,
                    source TEXT DEFAULT 'user',
                    status TEXT DEFAULT 'PENDING_CONFIRMATION',
                    detected_at TEXT NOT NULL,
                    resolved_at TEXT DEFAULT ''
                );

                -- Camada 4: Memória de Projetos (Arquitetura, Arquivos, Bugs, Testes e Progresso)
                CREATE TABLE IF NOT EXISTS project_memory (
                    project_key TEXT PRIMARY KEY,
                    uri TEXT NOT NULL,
                    project_name TEXT NOT NULL,
                    current_phase TEXT DEFAULT 'Fase 2/3',
                    status TEXT DEFAULT 'ACTIVE',
                    important_files_json TEXT DEFAULT '[]',
                    architecture_decisions_json TEXT DEFAULT '[]',
                    known_bugs_json TEXT DEFAULT '[]',
                    tests_json TEXT DEFAULT '[]',
                    l0_abstract TEXT DEFAULT '',
                    l1_overview TEXT DEFAULT '',
                    l2_detail TEXT DEFAULT '',
                    updated_at TEXT NOT NULL
                );

                -- Camada 5: Memória de Preferências (Estilo, Horários, Prioridades, Ferramentas Favoritas)
                CREATE TABLE IF NOT EXISTS preference_memory (
                    pref_key TEXT PRIMARY KEY,
                    uri TEXT NOT NULL,
                    category TEXT DEFAULT 'comunicacao',
                    pref_value TEXT NOT NULL,
                    source TEXT DEFAULT 'explicit_user',
                    confidence REAL DEFAULT 1.0,
                    updated_at TEXT NOT NULL
                );

                -- Resumos de Sessões Longas
                CREATE TABLE IF NOT EXISTS session_summaries (
                    session_id TEXT PRIMARY KEY,
                    uri TEXT NOT NULL,
                    turns_count INTEGER DEFAULT 0,
                    summary_text TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            try:
                conn.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(
                        uri UNINDEXED,
                        layer UNINDEXED,
                        item_key,
                        title,
                        content,
                        category
                    );
                    """
                )
                self._fts5_enabled = True
            except Exception:
                self._fts5_enabled = False
            conn.commit()

    def _index_fts(
        self,
        conn: sqlite3.Connection,
        uri: str,
        layer: str,
        item_key: str,
        title: str,
        content: str,
        category: str,
    ) -> None:
        if not self._fts5_enabled:
            return
        conn.execute("DELETE FROM memory_fts WHERE uri = ? AND item_key = ?;", (uri, item_key))
        conn.execute(
            "INSERT INTO memory_fts (uri, layer, item_key, title, content, category) VALUES (?, ?, ?, ?, ?, ?);",
            (uri, layer, item_key, title, content, category),
        )

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # MIGRAÇÃO ZERO-LOSS DOS 4 BANCOS LEGADOS
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def migrate_all_legacy_databases(self) -> Dict[str, int]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        stats = {
            "rafael_consciousness_facts": 0,
            "knowledge_graph_discoveries": 0,
            "karpathy_episodes": 0,
            "karpathy_nodes": 0,
            "karpathy_edges": 0,
            "karpathy_facts": 0,
            "jarvis_memory_turns": 0,
        }

        with self._connect() as conn:
            # 1. vault/rafael_consciousness.db
            rc_path = self.vault_dir / "rafael_consciousness.db"
            if rc_path.exists():
                try:
                    c1 = sqlite3.connect(str(rc_path))
                    cols = {r[1] for r in c1.execute("PRAGMA table_info(user_facts);").fetchall()}
                    if "category" in cols and "confidence" in cols:
                        rows = c1.execute("SELECT key, value, confidence, category, updated_at FROM user_facts;").fetchall()
                    elif "category" in cols:
                        rows = [(k, v, 1.0, cat, u) for (k, v, cat, u) in c1.execute("SELECT key, value, category, updated_at FROM user_facts;").fetchall()]
                    else:
                        rows = [(k, v, 1.0, "usuario", u) for (k, v, u) in c1.execute("SELECT key, value, updated_at FROM user_facts;").fetchall()]
                    c1.close()

                    for k, v, conf, cat, upd in rows:
                        uri = f"jarvis://user/facts/{k}"
                        l0 = f"{k}: {str(v)[:120]}"
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO semantic_memory
                            (fact_key, uri, title, value, category, l0_abstract, l1_overview, l2_detail, source, confidence, sensitivity, created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'rafael_consciousness.db', ?, 'personal', ?, ?);
                            """,
                            (k, uri, k, str(v), str(cat or "usuario"), l0, str(v)[:400], str(v), float(conf or 1.0), upd or now_str, upd or now_str),
                        )
                        self._index_fts(conn, uri, "semantic", k, k, str(v), str(cat or "usuario"))
                        stats["rafael_consciousness_facts"] += 1
                except Exception:
                    pass

            # 2. vault/knowledge_graph.db
            kg_path = self.vault_dir / "knowledge_graph.db"
            if kg_path.exists():
                try:
                    c2 = sqlite3.connect(str(kg_path))
                    rows = c2.execute(
                        "SELECT id, source, title, url, summary, stars, wiki_file, discovered_at FROM autonomous_discoveries;"
                    ).fetchall()
                    c2.close()
                    for row_id, src, title, url, summary, stars, wiki_file, disc_at in rows:
                        slug = f"disc_{row_id}_{re.sub(r'[^a-z0-9]+', '_', (title or '').lower()).strip('_')[:36]}"
                        uri = f"jarvis://agent/skills/{slug}"
                        full_val = f"{summary or ''} (Fonte: {src or 'web'} | URL: {url or ''})".strip()
                        l0 = f"[{src}] {title}: {(summary or '')[:110]}"
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO semantic_memory
                            (fact_key, uri, title, value, category, l0_abstract, l1_overview, l2_detail, source, confidence, sensitivity, file_path, created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0.9, 'public', ?, ?, ?);
                            """,
                            (
                                slug,
                                uri,
                                title or slug,
                                full_val,
                                src or "descoberta_web",
                                l0,
                                (summary or "")[:400],
                                full_val,
                                f"knowledge_graph.db:{src}",
                                wiki_file or "",
                                disc_at or now_str,
                                disc_at or now_str,
                            ),
                        )
                        self._index_fts(conn, uri, "semantic", slug, title or slug, full_val, src or "descoberta_web")
                        stats["knowledge_graph_discoveries"] += 1
                except Exception:
                    pass

            # 3. vault/karpathy_graph_db.json
            kp_path = self.vault_dir / "karpathy_graph_db.json"
            if kp_path.exists():
                try:
                    kdata = json.loads(kp_path.read_text(encoding="utf-8"))
                    # 3a. user_facts
                    for fk, fobj in kdata.get("user_facts", {}).items():
                        if isinstance(fobj, dict):
                            val = str(fobj.get("value", ""))
                            cat = str(fobj.get("category", "usuario"))
                            upd = str(fobj.get("updated_at", now_str))
                        else:
                            val = str(fobj)
                            cat = "usuario"
                            upd = now_str
                        uri = f"jarvis://user/facts/{fk}"
                        l0 = f"{fk}: {val[:120]}"
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO semantic_memory
                            (fact_key, uri, title, value, category, l0_abstract, l1_overview, l2_detail, source, confidence, sensitivity, created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'karpathy_graph_db.json', 1.0, 'personal', ?, ?);
                            """,
                            (fk, uri, fk, val, cat, l0, val[:400], val, upd, upd),
                        )
                        self._index_fts(conn, uri, "semantic", fk, fk, val, cat)
                        stats["karpathy_facts"] += 1

                    # 3b. knowledge_nodes
                    for nid, nobj in kdata.get("knowledge_nodes", {}).items():
                        title = str(nobj.get("title", nid))
                        cat = str(nobj.get("category", "conhecimento"))
                        summary = str(nobj.get("summary", ""))
                        fpath = str(nobj.get("file_path", ""))
                        upd = str(nobj.get("updated_at", now_str))
                        uri = f"jarvis://agent/skills/{nid}"
                        l0 = f"{title} ({cat}): {summary[:110]}"
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO semantic_memory
                            (fact_key, uri, title, value, category, l0_abstract, l1_overview, l2_detail, source, confidence, sensitivity, file_path, created_at, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'karpathy_graph_db.json', 0.95, 'internal', ?, ?, ?);
                            """,
                            (nid, uri, title, summary, cat, l0, summary[:400], summary, fpath, upd, upd),
                        )
                        self._index_fts(conn, uri, "semantic", nid, title, summary, cat)
                        stats["karpathy_nodes"] += 1

                    # 3c. knowledge_edges
                    for edge in kdata.get("knowledge_edges", []):
                        s_id = str(edge.get("source") or edge.get("source_slug") or edge.get("from") or "")
                        t_id = str(edge.get("target") or edge.get("target_slug") or edge.get("to") or "")
                        rel = str(edge.get("relation", "relacionado_a"))
                        w = float(edge.get("weight", 1.0))
                        if s_id and t_id:
                            conn.execute(
                                "INSERT OR IGNORE INTO semantic_edges (source_key, target_key, relation, weight, updated_at) VALUES (?, ?, ?, ?, ?);",
                                (s_id, t_id, rel, w, now_str),
                            )
                            stats["karpathy_edges"] += 1

                    # 3d. episodic_memory
                    for idx, ep in enumerate(kdata.get("episodic_memory", [])):
                        ts = str(ep.get("timestamp", now_str))
                        u_in = str(ep.get("user_input", ""))
                        a_rep = str(ep.get("assistant_reply", ""))
                        t_proc = str(ep.get("thought_process", ""))
                        t_used = str(ep.get("tool_used", "none"))
                        imp = int(ep.get("importance", 5))
                        ep_hash = hashlib.sha256(f"kp:{ts}:{u_in}:{a_rep[:120]}".encode("utf-8", errors="ignore")).hexdigest()[:24]
                        uri = f"jarvis://agent/episodes/{ep_hash}"
                        l0 = f"[{ts}] Usuário: {u_in[:60]} -> Jarvis: {a_rep[:60]}"
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO episodic_memory
                            (episode_hash, uri, session_id, timestamp, event_type, user_input, assistant_reply, thought_process, tool_used, importance, l0_abstract, source_db)
                            VALUES (?, ?, 'legacy_karpathy', ?, 'interaction', ?, ?, ?, ?, ?, ?, 'karpathy_graph_db.json');
                            """,
                            (ep_hash, uri, ts, u_in, a_rep, t_proc, t_used, imp, l0),
                        )
                        self._index_fts(conn, uri, "episodic", ep_hash, u_in[:80], f"{u_in}\n{a_rep}", t_used)
                        stats["karpathy_episodes"] += 1
                except Exception:
                    pass

            # 4. server/jarvis_memory.json
            jm_path = self.server_dir / "jarvis_memory.json"
            if jm_path.exists():
                try:
                    msgs = json.loads(jm_path.read_text(encoding="utf-8"))
                    if isinstance(msgs, list):
                        for idx, m in enumerate(msgs):
                            role = str(m.get("role", "user"))
                            content = str(m.get("content", ""))
                            if not content.strip():
                                continue
                            ep_hash = hashlib.sha256(f"jm:{idx}:{role}:{content[:160]}".encode("utf-8", errors="ignore")).hexdigest()[:24]
                            uri = f"jarvis://agent/episodes/{ep_hash}"
                            u_in = content if role == "user" else f"[Turno {role}]"
                            a_rep = content if role != "user" else ""
                            l0 = f"[{role.upper()}] {content[:110]}"
                            conn.execute(
                                """
                                INSERT OR IGNORE INTO episodic_memory
                                (episode_hash, uri, session_id, timestamp, event_type, user_input, assistant_reply, thought_process, tool_used, importance, l0_abstract, source_db)
                                VALUES (?, ?, 'legacy_short_term', ?, ?, ?, ?, 'short_term_history', 'memory_json', 4, ?, 'jarvis_memory.json');
                                """,
                                (ep_hash, uri, now_str, f"turn_{role}", u_in, a_rep, l0),
                            )
                            self._index_fts(conn, uri, "episodic", ep_hash, u_in[:80], content, f"turn_{role}")
                            stats["jarvis_memory_turns"] += 1
                except Exception:
                    pass

            # Semeia projeto e preferências padrão caso ainda não existam
            self._seed_default_project_and_preferences(conn, now_str)
            conn.commit()

        return stats

    def _seed_default_project_and_preferences(self, conn: sqlite3.Connection, now_str: str) -> None:
        proj_uri = "jarvis://resources/projects/jarvis_rafael_os"
        imp_files = [
            "server/core/model_router.py",
            "server/core/tool_manager.py",
            "server/core/memory_manager.py",
            "server/core/cognitive_engine.py",
            "server/cerebro.py",
            "server/server.js",
        ]
        arch_decisions = [
            "Padrão Strangler Fig preservando rotas :8080, voz Antonio e visão multi-monitor",
            "Banco unificado SQLite + FTS5 em vault/jarvis_memory.db com 5 camadas e árvore URI jarvis://",
            "Circuit Breaker de 3 estados por modelo/provedor no ModelRouter",
        ]
        test_files = [
            "tests/test_phase0_security_and_stability.py",
            "tests/test_phase2_and_phase3_foundation_memory.py",
        ]
        l0_txt = "J.A.R.V.I.S. // Rafael System v2.0 [Fase 2 & 3 - ACTIVE]"
        l1_txt = "Arquitetura modular em server/core/ integrando CognitiveEngine (10 etapas), MemoryManager (5 camadas + FTS5), ModelRouter e ToolManager."
        l2_txt = json.dumps(
            {
                "overview": l1_txt,
                "spec": "JARVIS_Master_Prompt_Autonomia_Autoevolucao.pdf v2.0",
                "important_files": imp_files,
                "architecture_decisions": arch_decisions,
                "tests": test_files,
            },
            ensure_ascii=False,
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO project_memory
            (project_key, uri, project_name, current_phase, status, important_files_json, architecture_decisions_json, known_bugs_json, tests_json, l0_abstract, l1_overview, l2_detail, updated_at)
            VALUES (?, ?, ?, ?, 'ACTIVE', ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                "jarvis_rafael_os",
                proj_uri,
                "J.A.R.V.I.S. // Rafael System v2.0",
                "Fase 2 & Fase 3 — Fundação Cognitiva e Memória em 5 Camadas",
                json.dumps(imp_files, ensure_ascii=False),
                json.dumps(arch_decisions, ensure_ascii=False),
                json.dumps([], ensure_ascii=False),
                json.dumps(test_files, ensure_ascii=False),
                l0_txt,
                l1_txt,
                l2_txt,
                now_str,
            ),
        )
        self._index_fts(
            conn,
            proj_uri,
            "project",
            "jarvis_rafael_os",
            "J.A.R.V.I.S. // Rafael System v2.0",
            "Arquitetura modular CognitiveEngine MemoryManager ModelRouter ToolManager",
            "projeto_ativo",
        )

        default_prefs = [
            ("idioma_padrao", "comunicacao", "Português do Brasil natural, direto, cordial e sem frases robóticas"),
            ("tratamento_usuario", "comunicacao", "Tratar o proprietário como Senhor Lukas com clareza e foco na próxima ação"),
            ("voz_preferida", "tts", "pt-BR-AntonioNeural (Edge-TTS)"),
        ]
        for pk, pcat, pval in default_prefs:
            puri = f"jarvis://user/preferences/{pk}"
            conn.execute(
                """
                INSERT OR IGNORE INTO preference_memory (pref_key, uri, category, pref_value, source, confidence, updated_at)
                VALUES (?, ?, ?, ?, 'system_seed', 1.0, ?);
                """,
                (pk, puri, pcat, pval, now_str),
            )
            self._index_fts(conn, puri, "preference", pk, pk, pval, pcat)

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # CAMADA 1 — MEMÓRIA DE TRABALHO (WORKING MEMORY)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def save_working_task(
        self,
        task_id: str,
        goal: str,
        current_step: int,
        step_name: str,
        status: str = "IN_PROGRESS",
        plan: Optional[List[Dict[str, Any]]] = None,
        tools_invoked: Optional[List[Dict[str, Any]]] = None,
        partial_results: Optional[Dict[str, Any]] = None,
        pending_items: Optional[List[str]] = None,
        retries: int = 0,
    ) -> Dict[str, Any]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        uri = f"jarvis://working/tasks/{task_id}"
        with self._connect() as conn:
            existing = conn.execute("SELECT created_at FROM working_memory WHERE task_id = ?;", (task_id,)).fetchone()
            created_at = existing["created_at"] if existing else now_str
            conn.execute(
                """
                INSERT OR REPLACE INTO working_memory
                (task_id, uri, goal, current_step, step_name, status, plan_json, tools_invoked_json, partial_results_json, pending_items_json, retries, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    task_id,
                    uri,
                    goal,
                    int(current_step),
                    step_name,
                    status,
                    json.dumps(plan or [], ensure_ascii=False),
                    json.dumps(tools_invoked or [], ensure_ascii=False),
                    json.dumps(partial_results or {}, ensure_ascii=False),
                    json.dumps(pending_items or [], ensure_ascii=False),
                    int(retries),
                    created_at,
                    now_str,
                ),
            )
            conn.commit()
        return self.get_working_task(task_id) or {}

    def get_working_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM working_memory WHERE task_id = ?;", (task_id,)).fetchone()
            if not row:
                return None
            return {
                "task_id": row["task_id"],
                "uri": row["uri"],
                "goal": row["goal"],
                "current_step": row["current_step"],
                "step_name": row["step_name"],
                "status": row["status"],
                "plan": json.loads(row["plan_json"] or "[]"),
                "tools_invoked": json.loads(row["tools_invoked_json"] or "[]"),
                "partial_results": json.loads(row["partial_results_json"] or "{}"),
                "pending_items": json.loads(row["pending_items_json"] or "[]"),
                "retries": row["retries"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }

    def list_incomplete_tasks(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT task_id FROM working_memory WHERE status IN ('IN_PROGRESS', 'PAUSED', 'WAITING_APPROVAL', 'AWAITING_APPROVAL') ORDER BY updated_at DESC;"
            ).fetchall()
        return [t for r in rows if (t := self.get_working_task(r["task_id"])) is not None]

    def list_interrupted_tasks(self) -> List[Dict[str, Any]]:
        return self.list_incomplete_tasks()

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # CAMADA 2 — MEMÓRIA EPISÓDICA (EPISODIC MEMORY)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def record_episode(
        self,
        user_input: str,
        assistant_reply: str,
        thought_process: str = "",
        tool_used: str = "none",
        error_encountered: str = "",
        solution_applied: str = "",
        importance: int = 5,
        session_id: str = "default",
        event_type: str = "interaction",
    ) -> Dict[str, Any]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ep_hash = hashlib.sha256(
            f"{session_id}:{user_input.strip()}:{assistant_reply.strip()[:200]}".encode("utf-8", errors="ignore")
        ).hexdigest()[:24]
        uri = f"jarvis://agent/episodes/{ep_hash}"
        l0 = f"[{now_str}] {user_input[:70]} -> {assistant_reply[:70]}"

        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO episodic_memory
                (episode_hash, uri, session_id, timestamp, event_type, user_input, assistant_reply, thought_process, tool_used, error_encountered, solution_applied, importance, l0_abstract, source_db)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'jarvis_core');
                """,
                (
                    ep_hash,
                    uri,
                    session_id,
                    now_str,
                    event_type,
                    user_input,
                    assistant_reply,
                    thought_process,
                    tool_used,
                    error_encountered,
                    solution_applied,
                    int(importance),
                    l0,
                ),
            )
            self._index_fts(
                conn,
                uri,
                "episodic",
                ep_hash,
                user_input[:80],
                f"{user_input}\n{assistant_reply}\n{error_encountered}\n{solution_applied}",
                event_type,
            )
            conn.commit()
        return {"episode_hash": ep_hash, "uri": uri, "timestamp": now_str}

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # CAMADA 3 — MEMÓRIA SEMÂNTICA + DETECÇÃO DE CONTRADIÇÕES SEM SOBRESCRITA SILENCIOSA
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def store_semantic_fact(
        self,
        fact_key: str,
        value: str,
        category: str = "usuario",
        title: Optional[str] = None,
        source: str = "user",
        confidence: float = 1.0,
        sensitivity: str = "personal",
        namespace: str = "user/facts",
        force_confirm: bool = False,
    ) -> Dict[str, Any]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_key = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", fact_key.strip().lower())
        clean_val = value.strip()
        uri = f"jarvis://{namespace.strip('/')}/{clean_key}"
        display_title = title or clean_key

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT fact_key, value, confidence, source FROM semantic_memory WHERE fact_key = ?;",
                (clean_key,),
            ).fetchone()

            if existing is not None:
                old_val = str(existing["value"]).strip()
                if old_val.lower() == clean_val.lower():
                    return {
                        "status": "UNCHANGED_DEDUPLICATED",
                        "fact_key": clean_key,
                        "uri": uri,
                        "value": old_val,
                        "conflict_detected": False,
                    }

                if not force_confirm:
                    cur = conn.execute(
                        """
                        INSERT INTO memory_conflicts
                        (fact_key, existing_value, proposed_value, existing_confidence, proposed_confidence, source, status, detected_at)
                        VALUES (?, ?, ?, ?, ?, ?, 'PENDING_CONFIRMATION', ?);
                        """,
                        (clean_key, old_val, clean_val, float(existing["confidence"]), float(confidence), source, now_str),
                    )
                    conflict_id = cur.lastrowid
                    conn.commit()
                    return {
                        "status": "CONFLICT_DETECTED",
                        "conflict_id": conflict_id,
                        "fact_key": clean_key,
                        "uri": uri,
                        "existing_value": old_val,
                        "proposed_value": clean_val,
                        "conflict_detected": True,
                        "requires_confirmation": True,
                        "message": (
                            f"Contradição detectada para '{clean_key}': valor atual é '{old_val}', "
                            f"novo valor informado é '{clean_val}'. Confirma a atualização?"
                        ),
                    }

                # Se confirmado explicitamente (force_confirm=True), registra histórico antes de atualizar
                conn.execute(
                    "INSERT INTO semantic_history (fact_key, old_value, new_value, reason, changed_at) VALUES (?, ?, ?, ?, ?);",
                    (clean_key, old_val, clean_val, f"Confirmado via {source}", now_str),
                )
                conn.execute(
                    "UPDATE memory_conflicts SET status = 'RESOLVED', resolved_at = ? WHERE fact_key = ? AND status = 'PENDING_CONFIRMATION';",
                    (now_str, clean_key),
                )

            l0 = f"{display_title}: {clean_val[:120]}"
            conn.execute(
                """
                INSERT OR REPLACE INTO semantic_memory
                (fact_key, uri, title, value, category, l0_abstract, l1_overview, l2_detail, source, confidence, sensitivity, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    clean_key,
                    uri,
                    display_title,
                    clean_val,
                    category,
                    l0,
                    clean_val[:400],
                    clean_val,
                    source,
                    float(confidence),
                    sensitivity,
                    now_str,
                    now_str,
                ),
            )
            self._index_fts(conn, uri, "semantic", clean_key, display_title, clean_val, category)
            conn.commit()

        return {
            "status": "STORED",
            "fact_key": clean_key,
            "uri": uri,
            "value": clean_val,
            "conflict_detected": False,
        }

    def resolve_conflict(self, conflict_id: int, accept_proposed: bool) -> Dict[str, Any]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM memory_conflicts WHERE id = ?;", (conflict_id,)).fetchone()
            if not row:
                return {"resolved": False, "error": f"Conflito #{conflict_id} não encontrado."}
            fact_key = row["fact_key"]
            proposed_val = row["proposed_value"]
            existing_val = row["existing_value"]
            source = row["source"]
            conf = float(row["proposed_confidence"])

            if not accept_proposed:
                conn.execute(
                    "UPDATE memory_conflicts SET status = 'REJECTED_KEPT_OLD', resolved_at = ? WHERE id = ?;",
                    (now_str, conflict_id),
                )
                conn.commit()
                return {"resolved": True, "fact_key": fact_key, "active_value": existing_val}

        res = self.store_semantic_fact(
            fact_key=fact_key,
            value=proposed_val,
            source=source,
            confidence=conf,
            force_confirm=True,
        )
        return {"resolved": True, "fact_key": fact_key, "active_value": res["value"]}

    def get_semantic_fact(self, fact_key: str) -> Optional[Dict[str, Any]]:
        clean_key = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", fact_key.strip().lower())
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM semantic_memory WHERE fact_key = ?;", (clean_key,)).fetchone()
            return dict(row) if row else None

    def list_pending_conflicts(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM memory_conflicts WHERE status = 'PENDING_CONFIRMATION' ORDER BY id DESC;"
            ).fetchall()
            return [dict(r) for r in rows]

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # CAMADA 4 & 5 — PROJETOS E PREFERÊNCIAS
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def upsert_project_memory(
        self,
        project_key: str,
        project_name: str,
        current_phase: str,
        status: str = "ACTIVE",
        important_files: Optional[List[str]] = None,
        architecture_decisions: Optional[List[str]] = None,
        known_bugs: Optional[List[str]] = None,
        tests: Optional[List[str]] = None,
        overview: str = "",
    ) -> Dict[str, Any]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_key = re.sub(r"[^a-zA-Z0-9_\-]", "_", project_key.strip().lower())
        uri = f"jarvis://resources/projects/{clean_key}"
        l0 = f"{project_name} [{current_phase} - {status}]"
        l1 = overview or f"Arquivos: {len(important_files or [])} | Decisões: {len(architecture_decisions or [])}"

        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO project_memory
                (project_key, uri, project_name, current_phase, status, important_files_json, architecture_decisions_json, known_bugs_json, tests_json, l0_abstract, l1_overview, l2_detail, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    clean_key,
                    uri,
                    project_name,
                    current_phase,
                    status,
                    json.dumps(important_files or [], ensure_ascii=False),
                    json.dumps(architecture_decisions or [], ensure_ascii=False),
                    json.dumps(known_bugs or [], ensure_ascii=False),
                    json.dumps(tests or [], ensure_ascii=False),
                    l0,
                    l1,
                    json.dumps(
                        {
                            "important_files": important_files or [],
                            "architecture_decisions": architecture_decisions or [],
                            "known_bugs": known_bugs or [],
                            "tests": tests or [],
                        },
                        ensure_ascii=False,
                    ),
                    now_str,
                ),
            )
            self._index_fts(conn, uri, "project", clean_key, project_name, f"{l0}\n{l1}", status)
            conn.commit()
        return {"project_key": clean_key, "uri": uri, "updated_at": now_str}

    def set_preference(
        self,
        pref_key: str,
        pref_value: str,
        category: str = "comunicacao",
        source: str = "explicit_user",
        confidence: float = 1.0,
    ) -> Dict[str, Any]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_key = re.sub(r"[^a-zA-Z0-9_\-]", "_", pref_key.strip().lower())
        uri = f"jarvis://user/preferences/{clean_key}"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO preference_memory (pref_key, uri, category, pref_value, source, confidence, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (clean_key, uri, category, pref_value.strip(), source, float(confidence), now_str),
            )
            self._index_fts(conn, uri, "preference", clean_key, clean_key, pref_value.strip(), category)
            conn.commit()
        return {"pref_key": clean_key, "uri": uri, "pref_value": pref_value.strip()}

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # BUSCA RELEVANTE FTS5 & NAVEGAÇÃO HIERÁRQUICA (L0 / L1 / L2)
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def search_fts(self, query: str, limit: int = 8) -> List[Dict[str, Any]]:
        tokens = [re.sub(r"[^\w]", "", w.lower()) for w in (query or "").split() if len(w) >= 3]
        with self._connect() as conn:
            if self._fts5_enabled and tokens:
                fts_query = " OR ".join([f'"{t}"' for t in tokens[:8]])
                try:
                    rows = conn.execute(
                        """
                        SELECT uri, layer, item_key, title, snippet(memory_fts, 4, '[', ']', '...', 24) AS excerpt, category, bm25(memory_fts) AS score
                        FROM memory_fts
                        WHERE memory_fts MATCH ?
                        ORDER BY score
                        LIMIT ?;
                        """,
                        (fts_query, limit),
                    ).fetchall()
                    if rows:
                        return [dict(r) for r in rows]
                except Exception:
                    pass

            # Fallback por substring se a query tiver símbolos especiais ou termos curtos
            q_like = f"%{(query or '').strip()[:40]}%"
            rows_sem = conn.execute(
                "SELECT uri, 'semantic' AS layer, fact_key AS item_key, title, l0_abstract AS excerpt, category FROM semantic_memory WHERE title LIKE ? OR value LIKE ? LIMIT ?;",
                (q_like, q_like, limit),
            ).fetchall()
            return [dict(r) for r in rows_sem]

    def browse_hierarchy(self, uri_prefix: str = "jarvis://", depth: str = "L0", limit: int = 25) -> List[Dict[str, Any]]:
        """
        Navega pela árvore hierárquica de contexto:
          - jarvis://resources/projects/...
          - jarvis://user/preferences/...
          - jarvis://user/facts/...
          - jarvis://agent/episodes/...
          - jarvis://agent/skills/...
          - jarvis://working/tasks/...
        Retornando apenas o nível de detalhe solicitado (L0, L1 ou L2).
        """
        raw_prefix = (uri_prefix or "jarvis://").strip()
        if raw_prefix.lower().startswith("viking://"):
            raw_prefix = "jarvis://" + raw_prefix[len("viking://"):]
        prefix = raw_prefix if raw_prefix.startswith("jarvis://") else f"jarvis://{raw_prefix.lstrip('/')}"
        like_pat = f"{prefix}%"
        items: List[Dict[str, Any]] = []

        with self._connect() as conn:
            if prefix.startswith("jarvis://resources/projects") or prefix == "jarvis://":
                for r in conn.execute("SELECT * FROM project_memory WHERE uri LIKE ? LIMIT ?;", (like_pat, limit)).fetchall():
                    payload = r["l0_abstract"] if depth == "L0" else (r["l1_overview"] if depth == "L1" else r["l2_detail"])
                    items.append({"uri": r["uri"], "layer": "project", "content": payload, "updated_at": r["updated_at"]})

            if prefix.startswith("jarvis://user/preferences") or prefix == "jarvis://":
                for r in conn.execute("SELECT * FROM preference_memory WHERE uri LIKE ? LIMIT ?;", (like_pat, limit)).fetchall():
                    items.append({"uri": r["uri"], "layer": "preference", "content": f"{r['pref_key']}: {r['pref_value']}", "updated_at": r["updated_at"]})

            if (
                prefix.startswith(("jarvis://user/facts", "jarvis://agent/skills", "jarvis://agent/legion_281", "jarvis://agent/"))
                or prefix == "jarvis://"
                or not prefix.startswith(("jarvis://resources/projects", "jarvis://user/preferences", "jarvis://agent/episodes", "jarvis://working/tasks"))
            ):
                for r in conn.execute("SELECT * FROM semantic_memory WHERE uri LIKE ? LIMIT ?;", (like_pat, limit)).fetchall():
                    payload = r["l0_abstract"] if depth == "L0" else (r["l1_overview"] if depth == "L1" else r["l2_detail"])
                    items.append({"uri": r["uri"], "layer": "semantic", "title": r["title"], "category": r["category"], "content": payload, "confidence": r["confidence"], "updated_at": r["updated_at"]})

            if prefix.startswith("jarvis://agent/episodes") or prefix == "jarvis://":
                for r in conn.execute("SELECT * FROM episodic_memory WHERE uri LIKE ? ORDER BY id DESC LIMIT ?;", (like_pat, min(limit, 10))).fetchall():
                    payload = r["l0_abstract"] if depth == "L0" else f"Usuário: {r['user_input']}\nJarvis: {r['assistant_reply']}"
                    items.append({"uri": r["uri"], "layer": "episodic", "content": payload, "timestamp": r["timestamp"]})

            if prefix.startswith("jarvis://working/tasks") or prefix == "jarvis://":
                for r in conn.execute("SELECT * FROM working_memory WHERE uri LIKE ? ORDER BY updated_at DESC LIMIT ?;", (like_pat, min(limit, 10))).fetchall():
                    items.append(
                        {
                            "uri": r["uri"],
                            "layer": "working",
                            "content": f"[{r['status']}] Passo {r['current_step']}/10 ({r['step_name']}): {r['goal']}",
                            "updated_at": r["updated_at"],
                        }
                    )

        return items[:limit]

    def retrieve_relevant_context(self, query: str, limit: int = 6, depth: str = "L1") -> str:
        """
        Recupera contexto cirúrgico relevante das 5 camadas (sem despejar 16-20 mensagens brutas).
        """
        sections: List[str] = []

        # 1. Preferências ativas do usuário (Camada 5)
        prefs = self.browse_hierarchy("jarvis://user/preferences", depth="L0", limit=5)
        if prefs:
            sections.append("[PREFERÊNCIAS DO USUÁRIO]:\n" + "\n".join([f"- {p['content']}" for p in prefs]))

        # 2. Projetos ativos (Camada 4)
        projs = self.browse_hierarchy("jarvis://resources/projects", depth=depth, limit=2)
        if projs:
            sections.append("[PROJETOS ATIVOS]:\n" + "\n".join([f"- ({p['uri']}) {p['content']}" for p in projs]))

        # 3. Tarefas em andamento na Memória de Trabalho (Camada 1)
        tasks = self.list_incomplete_tasks()
        if tasks:
            t_lines = [f"- Task {t['task_id']}: {t['goal']} (Etapa {t['current_step']}/10 - {t['step_name']})" for t in tasks[:3]]
            sections.append("[TAREFAS EM ANDAMENTO]:\n" + "\n".join(t_lines))

        # 4. Busca Semântica e Episódica por relevância FTS5 (Camadas 2 e 3)
        hits = self.search_fts(query, limit=limit)
        if hits:
            h_lines = [f"- [{h['layer'].upper()} | {h['uri']}] {h['title']}: {h['excerpt']}" for h in hits]
            sections.append("[MEMÓRIAS RELEVANTES RECUPERADAS (FTS5)]:\n" + "\n".join(h_lines))

        return "\n\n".join(sections)

    # ═══════════════════════════════════════════════════════════════════════════════════════
    # HIGIENE DE MEMÓRIA: SUMARIZAÇÃO, ESQUECIMENTO (FORGET), CORREÇÃO E EXPORTAÇÃO
    # ═══════════════════════════════════════════════════════════════════════════════════════
    def summarize_session(self, session_id: str = "default", keep_recent: int = 6) -> Dict[str, Any]:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, timestamp, user_input, assistant_reply FROM episodic_memory WHERE session_id = ? ORDER BY id ASC;",
                (session_id,),
            ).fetchall()
            if len(rows) <= keep_recent:
                return {"summarized": False, "turns_count": len(rows), "message": "Sessão curta; não requer compressão."}

            to_compress = rows[:-keep_recent]
            bullets = [
                f"- [{r['timestamp']}] {str(r['user_input'])[:80]} => {str(r['assistant_reply'])[:100]}"
                for r in to_compress[-15:]
            ]
            summary_text = f"Resumo consolidado de {len(to_compress)} turnos da sessão '{session_id}':\n" + "\n".join(bullets)
            uri = f"jarvis://agent/episodes/summary_{session_id}"
            conn.execute(
                """
                INSERT OR REPLACE INTO session_summaries (session_id, uri, turns_count, summary_text, created_at)
                VALUES (?, ?, ?, ?, ?);
                """,
                (session_id, uri, len(to_compress), summary_text, now_str),
            )
            self._index_fts(conn, uri, "session_summary", session_id, f"Resumo Sessão {session_id}", summary_text, "summary")
            conn.commit()
            return {"summarized": True, "compressed_turns": len(to_compress), "uri": uri, "summary": summary_text}

    def forget_memory(self, key_or_uri: str) -> Dict[str, Any]:
        target = key_or_uri.strip()
        deleted = 0
        with self._connect() as conn:
            for table, col in (
                ("semantic_memory", "fact_key"),
                ("semantic_memory", "uri"),
                ("preference_memory", "pref_key"),
                ("preference_memory", "uri"),
                ("episodic_memory", "episode_hash"),
                ("episodic_memory", "uri"),
                ("working_memory", "task_id"),
                ("working_memory", "uri"),
            ):
                cur = conn.execute(f"DELETE FROM {table} WHERE {col} = ?;", (target,))
                deleted += cur.rowcount
            if self._fts5_enabled:
                conn.execute("DELETE FROM memory_fts WHERE uri = ? OR item_key = ?;", (target, target))
            conn.commit()
        return {"forgotten": deleted > 0, "deleted_records": deleted, "target": target}

    def get_memory_stats(self) -> Dict[str, Any]:
        with self._connect() as conn:
            return {
                "db_path": str(self.db_path),
                "fts5_enabled": self._fts5_enabled,
                "working_tasks": conn.execute("SELECT COUNT(*) FROM working_memory;").fetchone()[0],
                "episodic_count": conn.execute("SELECT COUNT(*) FROM episodic_memory;").fetchone()[0],
                "semantic_count": conn.execute("SELECT COUNT(*) FROM semantic_memory;").fetchone()[0],
                "semantic_edges_count": conn.execute("SELECT COUNT(*) FROM semantic_edges;").fetchone()[0],
                "project_count": conn.execute("SELECT COUNT(*) FROM project_memory;").fetchone()[0],
                "preference_count": conn.execute("SELECT COUNT(*) FROM preference_memory;").fetchone()[0],
                "pending_conflicts": conn.execute(
                    "SELECT COUNT(*) FROM memory_conflicts WHERE status = 'PENDING_CONFIRMATION';"
                ).fetchone()[0],
            }

    def export_all_memories(self) -> Dict[str, Any]:
        with self._connect() as conn:
            return {
                "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "stats": self.get_memory_stats(),
                "working_memory": [dict(r) for r in conn.execute("SELECT * FROM working_memory;").fetchall()],
                "preferences": [dict(r) for r in conn.execute("SELECT * FROM preference_memory;").fetchall()],
                "projects": [dict(r) for r in conn.execute("SELECT * FROM project_memory;").fetchall()],
                "user_facts": [
                    dict(r)
                    for r in conn.execute("SELECT * FROM semantic_memory WHERE uri LIKE 'jarvis://user/facts/%';").fetchall()
                ],
                "pending_conflicts": self.list_pending_conflicts(),
            }

    @staticmethod
    def _contains_sensitive_or_secret_data(text: str) -> bool:
        if not text:
            return False
        secret_patterns = (
            r"AIza[0-9A-Za-z\-_]{25,}",
            r"AQ\.[0-9A-Za-z\-_]{20,}",
            r"sk-or-v1-[0-9a-fA-F]{32,}",
            r"\bsk-[0-9A-Za-z\-_]{20,}\b",
            r"\bgsk_[0-9A-Za-z]{20,}\b",
            r"\bfigd_[0-9A-Za-z\-_]{20,}\b",
            r"(?i)\b(?:password|senha|api_key|secret_key|private_key|access_token)\s*[:=]\s*['\"]?[^\s'\"]{6,}",
            r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b",
            r"REDACTED_",
        )
        return any(re.search(pat, text) for pat in secret_patterns)

    def export_jarvis_dataset_for_unsloth(
        self,
        output_path: Optional[Path] = None,
        categories: Optional[List[str]] = None,
        min_confidence: float = 0.7,
        min_importance: int = 5,
        include_episodic: bool = True,
        include_semantic: bool = True,
        include_preferences: bool = True,
        limit: int = 2000,
    ) -> Dict[str, Any]:
        """
        Exporta dataset JSONL validado para fine-tuning Unsloth (ShareGPT + Alpaca format):
          - Inclui somente memórias aprovadas (exclui fact_keys com conflito PENDING_CONFIRMATION).
          - Filtra rigorosamente segredos, credenciais, tokens e dados sensíveis.
          - Permite seleção explícita de categorias (`categories`).
          - Preserva 100% da memória original intacta (leitura pura).
          - Referência: https://github.com/unslothai/unsloth
        """
        target_path = Path(output_path) if output_path else (self.vault_dir / "datasets" / "jarvis_unsloth_dataset.jsonl")
        target_path.parent.mkdir(parents=True, exist_ok=True)
        allowed_cats = {c.strip().lower() for c in categories if c.strip()} if categories else None

        records: List[Dict[str, Any]] = []
        skipped_unapproved = 0
        skipped_sensitive = 0
        skipped_category = 0

        system_prompt = (
            "Você é o J.A.R.V.I.S. (RAFAEL OS), assistente executivo e engenheiro de sistemas sênior. "
            "Responda com precisão técnica, clareza e honestidade epistêmica."
        )

        with self._connect() as conn:
            pending_conflict_keys = {
                str(r["fact_key"])
                for r in conn.execute(
                    "SELECT fact_key FROM memory_conflicts WHERE status = 'PENDING_CONFIRMATION';"
                ).fetchall()
            }

            if include_semantic:
                sem_rows = conn.execute(
                    "SELECT * FROM semantic_memory ORDER BY updated_at DESC LIMIT ?;",
                    (limit,),
                ).fetchall()
                for r in sem_rows:
                    fkey = str(r["fact_key"])
                    cat = str(r["category"] or "geral").lower()
                    sens = str(r["sensitivity"] or "internal").lower()
                    conf = float(r["confidence"] or 0.0)
                    title = str(r["title"] or fkey).strip()
                    val = str(r["value"] or "").strip()

                    if fkey in pending_conflict_keys or conf < min_confidence:
                        skipped_unapproved += 1
                        continue
                    if sens in ("secret", "confidential", "restricted", "credentials", "private_secret"):
                        skipped_sensitive += 1
                        continue
                    if allowed_cats is not None and cat not in allowed_cats:
                        skipped_category += 1
                        continue
                    if self._contains_sensitive_or_secret_data(f"{title}\n{val}"):
                        skipped_sensitive += 1
                        continue
                    if not val:
                        continue

                    instruction = f"Consulte o conhecimento verificado do J.A.R.V.I.S. sobre '{title}' (categoria: {cat})."
                    records.append(
                        {
                            "instruction": instruction,
                            "input": f"URI: {r['uri']}",
                            "output": val,
                            "conversations": [
                                {"from": "system", "value": system_prompt},
                                {"from": "human", "value": instruction},
                                {"from": "gpt", "value": val},
                            ],
                            "metadata": {
                                "uri": r["uri"],
                                "layer": "semantic",
                                "category": cat,
                                "confidence": conf,
                                "source": r["source"],
                                "approved": True,
                            },
                        }
                    )

            if include_preferences:
                pref_rows = conn.execute("SELECT * FROM preference_memory ORDER BY updated_at DESC;").fetchall()
                for r in pref_rows:
                    cat = str(r["category"] or "preferencia").lower()
                    conf = float(r["confidence"] or 0.0)
                    pkey = str(r["pref_key"]).strip()
                    pval = str(r["pref_value"]).strip()

                    if conf < min_confidence:
                        skipped_unapproved += 1
                        continue
                    if allowed_cats is not None and cat not in allowed_cats and "preference" not in allowed_cats and "preferencia" not in allowed_cats:
                        skipped_category += 1
                        continue
                    if self._contains_sensitive_or_secret_data(f"{pkey}\n{pval}"):
                        skipped_sensitive += 1
                        continue
                    if not pval:
                        continue

                    instruction = f"Qual é a preferência verificada configurada para '{pkey}'?"
                    records.append(
                        {
                            "instruction": instruction,
                            "input": f"URI: {r['uri']}",
                            "output": pval,
                            "conversations": [
                                {"from": "system", "value": system_prompt},
                                {"from": "human", "value": instruction},
                                {"from": "gpt", "value": pval},
                            ],
                            "metadata": {
                                "uri": r["uri"],
                                "layer": "preference",
                                "category": cat,
                                "confidence": conf,
                                "source": r["source"],
                                "approved": True,
                            },
                        }
                    )

            if include_episodic:
                ep_rows = conn.execute(
                    "SELECT * FROM episodic_memory WHERE importance >= ? ORDER BY id DESC LIMIT ?;",
                    (min_importance, limit),
                ).fetchall()
                for r in ep_rows:
                    ev_type = str(r["event_type"] or "interaction").lower()
                    u_in = str(r["user_input"] or "").strip()
                    a_out = str(r["assistant_reply"] or "").strip()
                    err_enc = str(r["error_encountered"] or "").strip()

                    if err_enc and not str(r["solution_applied"] or "").strip():
                        skipped_unapproved += 1
                        continue
                    if allowed_cats is not None and ev_type not in allowed_cats and "episodic" not in allowed_cats:
                        skipped_category += 1
                        continue
                    if self._contains_sensitive_or_secret_data(f"{u_in}\n{a_out}"):
                        skipped_sensitive += 1
                        continue
                    if not u_in or not a_out:
                        continue

                    records.append(
                        {
                            "instruction": u_in,
                            "input": "",
                            "output": a_out,
                            "conversations": [
                                {"from": "system", "value": system_prompt},
                                {"from": "human", "value": u_in},
                                {"from": "gpt", "value": a_out},
                            ],
                            "metadata": {
                                "uri": r["uri"],
                                "layer": "episodic",
                                "category": ev_type,
                                "importance": int(r["importance"] or 5),
                                "source": r["source_db"],
                                "approved": True,
                            },
                        }
                    )

        lines_written = 0
        with target_path.open("w", encoding="utf-8") as f:
            for item in records[:limit]:
                line = json.dumps(item, ensure_ascii=False)
                json.loads(line)  # Validação estrita de cada linha JSONL
                f.write(line + "\n")
                lines_written += 1

        return {
            "status": "EXPORTED",
            "format": "jsonl_unsloth_sharegpt_alpaca",
            "reference": "https://github.com/unslothai/unsloth",
            "output_path": str(target_path),
            "records_exported": lines_written,
            "categories_filter": sorted(list(allowed_cats)) if allowed_cats else "ALL",
            "skipped_unapproved_or_conflicted": skipped_unapproved,
            "skipped_sensitive_or_secrets": skipped_sensitive,
            "skipped_by_category": skipped_category,
            "original_memory_preserved": True,
        }


def export_jarvis_dataset_for_unsloth(
    memory_manager: Optional[MemoryManager] = None,
    output_path: Optional[Path] = None,
    categories: Optional[List[str]] = None,
    min_confidence: float = 0.7,
    min_importance: int = 5,
    limit: int = 2000,
) -> Dict[str, Any]:
    mm = memory_manager or MemoryManager(auto_migrate_legacy=False)
    return mm.export_jarvis_dataset_for_unsloth(
        output_path=output_path,
        categories=categories,
        min_confidence=min_confidence,
        min_importance=min_importance,
        limit=limit,
    )
