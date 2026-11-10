"""
═══════════════════════════════════════════════════════════════════════════════════════════
FASE 0 — INTEGRIDADE, BACKUP ATÔMICO, PLANO DE MIGRAÇÃO ZERO-LOSS E ROLLBACK TESTÁVEL
═══════════════════════════════════════════════════════════════════════════════════════════
Gerencia os 4 bancos de dados atuais do projeto:
  1. vault/rafael_consciousness.db (SQLite)
  2. vault/knowledge_graph.db      (SQLite)
  3. vault/karpathy_graph_db.json  (JSON Graph DB)
  4. server/jarvis_memory.json     (JSON Short-Term History)
Mais arquivos auxiliares de estado (vault/active_evolutions.json, vault/version.json).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SERVER_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SERVER_DIR.parent
VAULT_DIR = PROJECT_ROOT / "vault"
BACKUPS_ROOT = VAULT_DIR / "backups"

CORE_DATABASES: List[Tuple[str, str]] = [
    ("vault/rafael_consciousness.db", "sqlite"),
    ("vault/knowledge_graph.db", "sqlite"),
    ("vault/karpathy_graph_db.json", "json_dict"),
    ("server/jarvis_memory.json", "json_list"),
]

AUX_STATE_FILES: List[Tuple[str, str]] = [
    ("vault/active_evolutions.json", "json_list"),
    ("vault/version.json", "json_dict"),
]


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_database_file(file_path: Path, db_type: str) -> Dict[str, Any]:
    if not file_path.exists():
        return {
            "exists": False,
            "valid": False,
            "size_bytes": 0,
            "sha256": None,
            "records": {},
            "total_records": 0,
            "error": "Arquivo ausente",
        }

    size_bytes = file_path.stat().st_size
    sha256 = compute_sha256(file_path)

    if db_type == "sqlite":
        try:
            conn = sqlite3.connect(str(file_path))
            cur = conn.cursor()
            integ_rows = cur.execute("PRAGMA integrity_check;").fetchall()
            integrity_status = integ_rows[0][0] if integ_rows else "unknown"
            tables = [
                r[0]
                for r in cur.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
                ).fetchall()
            ]
            table_counts: Dict[str, int] = {}
            for t in tables:
                table_counts[t] = int(cur.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0])
            conn.close()
            is_valid = integrity_status.lower() == "ok"
            return {
                "exists": True,
                "valid": is_valid,
                "integrity_check": integrity_status,
                "size_bytes": size_bytes,
                "sha256": sha256,
                "records": table_counts,
                "total_records": sum(table_counts.values()),
                "error": None if is_valid else f"PRAGMA integrity_check={integrity_status}",
            }
        except Exception as e:
            return {
                "exists": True,
                "valid": False,
                "size_bytes": size_bytes,
                "sha256": sha256,
                "records": {},
                "total_records": 0,
                "error": str(e),
            }

    # JSON validation
    try:
        raw_text = file_path.read_text(encoding="utf-8")
        parsed = json.loads(raw_text)
        if db_type == "json_dict":
            if not isinstance(parsed, dict):
                return {
                    "exists": True,
                    "valid": False,
                    "size_bytes": size_bytes,
                    "sha256": sha256,
                    "records": {},
                    "total_records": 0,
                    "error": f"Esperado dict JSON, obtido {type(parsed).__name__}",
                }
            counts = {
                k: (len(v) if isinstance(v, (list, dict)) else 1)
                for k, v in parsed.items()
            }
            return {
                "exists": True,
                "valid": True,
                "integrity_check": "ok",
                "size_bytes": size_bytes,
                "sha256": sha256,
                "records": counts,
                "total_records": sum(counts.values()),
                "error": None,
            }
        else:
            if not isinstance(parsed, list):
                return {
                    "exists": True,
                    "valid": False,
                    "size_bytes": size_bytes,
                    "sha256": sha256,
                    "records": {},
                    "total_records": 0,
                    "error": f"Esperado list JSON, obtido {type(parsed).__name__}",
                }
            return {
                "exists": True,
                "valid": True,
                "integrity_check": "ok",
                "size_bytes": size_bytes,
                "sha256": sha256,
                "records": {"items": len(parsed)},
                "total_records": len(parsed),
                "error": None,
            }
    except Exception as e:
        return {
            "exists": True,
            "valid": False,
            "size_bytes": size_bytes,
            "sha256": sha256,
            "records": {},
            "total_records": 0,
            "error": str(e),
        }


def verify_all_databases(root_dir: Path = PROJECT_ROOT) -> Dict[str, Any]:
    report: Dict[str, Any] = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "root_dir": str(root_dir),
        "all_valid": True,
        "databases": {},
        "auxiliary": {},
    }
    for rel_path, db_type in CORE_DATABASES:
        info = inspect_database_file(root_dir / rel_path, db_type)
        report["databases"][rel_path] = info
        if not info["valid"]:
            report["all_valid"] = False

    for rel_path, db_type in AUX_STATE_FILES:
        p = root_dir / rel_path
        if p.exists():
            report["auxiliary"][rel_path] = inspect_database_file(p, db_type)
    return report


def create_atomic_backup(
    root_dir: Path = PROJECT_ROOT,
    backup_root: Path = BACKUPS_ROOT,
    tag: str = "phase0",
) -> Dict[str, Any]:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = backup_root / f"{tag}_{ts}"
    backup_dir.mkdir(parents=True, exist_ok=True)

    manifest: Dict[str, Any] = {
        "backup_id": f"{tag}_{ts}",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source_root": str(root_dir),
        "backup_dir": str(backup_dir),
        "files": {},
    }

    for rel_path, db_type in CORE_DATABASES + AUX_STATE_FILES:
        src = root_dir / rel_path
        if not src.exists():
            continue
        dst = backup_dir / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)

        if db_type == "sqlite":
            src_conn = sqlite3.connect(str(src))
            dst_conn = sqlite3.connect(str(dst))
            with dst_conn:
                src_conn.backup(dst_conn)
            dst_conn.close()
            src_conn.close()
        else:
            shutil.copy2(src, dst)

        src_info = inspect_database_file(src, db_type)
        dst_info = inspect_database_file(dst, db_type)
        if not dst_info["valid"] or src_info["total_records"] != dst_info["total_records"]:
            raise RuntimeError(f"Falha na verificação pós-backup de {rel_path}")

        manifest["files"][rel_path] = {
            "db_type": db_type,
            "size_bytes": dst_info["size_bytes"],
            "sha256": dst_info["sha256"],
            "source_sha256": src_info["sha256"],
            "records": dst_info["records"],
            "total_records": dst_info["total_records"],
        }

    manifest_file = backup_dir / "manifest.json"
    manifest_file.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def rollback_from_backup(backup_dir: Path, target_root: Path = PROJECT_ROOT) -> Dict[str, Any]:
    manifest_file = backup_dir / "manifest.json"
    if not manifest_file.exists():
        raise FileNotFoundError(f"Manifesto de backup não encontrado em {manifest_file}")

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    restored_files: Dict[str, Any] = {}

    for rel_path, meta in manifest.get("files", {}).items():
        backup_file = backup_dir / rel_path
        if not backup_file.exists():
            raise FileNotFoundError(f"Arquivo de backup ausente: {backup_file}")

        actual_hash = compute_sha256(backup_file)
        if actual_hash != meta["sha256"]:
            raise ValueError(
                f"Checksum SHA-256 divergente no backup de {rel_path}: esperado {meta['sha256']}, obtido {actual_hash}"
            )

        target_file = target_root / rel_path
        target_file.parent.mkdir(parents=True, exist_ok=True)

        if meta["db_type"] == "sqlite":
            if target_file.exists():
                target_file.unlink()
            src_conn = sqlite3.connect(str(backup_file))
            dst_conn = sqlite3.connect(str(target_file))
            with dst_conn:
                src_conn.backup(dst_conn)
            dst_conn.close()
            src_conn.close()
        else:
            shutil.copy2(backup_file, target_file)

        post_info = inspect_database_file(target_file, meta["db_type"])
        if not post_info["valid"] or post_info["total_records"] != meta["total_records"]:
            raise RuntimeError(f"Falha de integridade após restaurar {rel_path}")

        restored_files[rel_path] = {
            "restored": True,
            "total_records": post_info["total_records"],
            "sha256": post_info["sha256"],
        }

    return {
        "status": "ROLLBACK_OK",
        "backup_id": manifest.get("backup_id"),
        "target_root": str(target_root),
        "restored_files": restored_files,
    }


def plan_and_dryrun_migration(root_dir: Path = PROJECT_ROOT) -> Dict[str, Any]:
    """
    Executa um ensaio real (dry-run) de unificação dos 4 bancos para um banco SQLite + FTS5
    de staging, comprovando zero perda de registros sem alterar os arquivos de produção.
    """
    staging_dir = BACKUPS_ROOT / "migration_staging"
    staging_dir.mkdir(parents=True, exist_ok=True)
    staging_db = staging_dir / "jarvis_unified_staging.db"
    if staging_db.exists():
        staging_db.unlink()

    # 1. Contabiliza origem
    rc_db = root_dir / "vault/rafael_consciousness.db"
    kg_db = root_dir / "vault/knowledge_graph.db"
    karpathy_json = root_dir / "vault/karpathy_graph_db.json"
    jarvis_mem_json = root_dir / "server/jarvis_memory.json"

    conn_out = sqlite3.connect(str(staging_db))
    cur_out = conn_out.cursor()
    cur_out.executescript(
        """
        CREATE TABLE IF NOT EXISTS unified_user_facts (
            fact_key TEXT PRIMARY KEY,
            fact_value TEXT,
            category TEXT,
            source_db TEXT,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS unified_episodic_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            role_or_tool TEXT,
            user_input TEXT,
            assistant_reply TEXT,
            thought_process TEXT,
            importance INTEGER,
            source_db TEXT
        );
        CREATE TABLE IF NOT EXISTS unified_knowledge_nodes (
            id TEXT PRIMARY KEY,
            title TEXT,
            category TEXT,
            summary TEXT,
            file_path TEXT,
            updated_at TEXT,
            source_db TEXT
        );
        CREATE TABLE IF NOT EXISTS unified_knowledge_edges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id TEXT,
            target_id TEXT,
            relation TEXT,
            weight REAL,
            source_db TEXT
        );
        CREATE TABLE IF NOT EXISTS unified_autonomous_discoveries (
            id INTEGER PRIMARY KEY,
            source TEXT,
            title TEXT,
            url TEXT,
            summary TEXT,
            stars INTEGER,
            wiki_file TEXT,
            discovered_at TEXT,
            source_db TEXT
        );
        """
    )

    counts_source = {
        "rafael_consciousness.user_facts": 0,
        "knowledge_graph.autonomous_discoveries": 0,
        "karpathy_graph_db.episodic_memory": 0,
        "karpathy_graph_db.knowledge_nodes": 0,
        "karpathy_graph_db.knowledge_edges": 0,
        "karpathy_graph_db.user_facts": 0,
        "jarvis_memory.messages": 0,
    }

    # Migra rafael_consciousness.db (suporta schema de 3 ou 4 colunas em user_facts)
    if rc_db.exists():
        c1 = sqlite3.connect(str(rc_db))
        cols = [r[1] for r in c1.execute("PRAGMA table_info(user_facts)").fetchall()]
        if "category" in cols:
            rows = c1.execute("SELECT key, value, category, updated_at FROM user_facts").fetchall()
        else:
            raw_rows = c1.execute("SELECT key, value, updated_at FROM user_facts").fetchall()
            rows = [(k, v, "geral", upd) for (k, v, upd) in raw_rows]
        counts_source["rafael_consciousness.user_facts"] = len(rows)
        for k, v, cat, upd in rows:
            cur_out.execute(
                "INSERT OR REPLACE INTO unified_user_facts VALUES (?, ?, ?, ?, ?)",
                (k, v, cat, "rafael_consciousness.db", upd),
            )
        c1.close()

    # Migra knowledge_graph.db
    if kg_db.exists():
        c2 = sqlite3.connect(str(kg_db))
        rows = c2.execute(
            "SELECT id, source, title, url, summary, stars, wiki_file, discovered_at FROM autonomous_discoveries"
        ).fetchall()
        counts_source["knowledge_graph.autonomous_discoveries"] = len(rows)
        for r in rows:
            cur_out.execute(
                "INSERT OR REPLACE INTO unified_autonomous_discoveries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (*r, "knowledge_graph.db"),
            )
        c2.close()

    # Migra karpathy_graph_db.json
    if karpathy_json.exists():
        kdata = json.loads(karpathy_json.read_text(encoding="utf-8"))
        ep_list = kdata.get("episodic_memory", [])
        nodes_dict = kdata.get("knowledge_nodes", {})
        edges_list = kdata.get("knowledge_edges", [])
        facts_dict = kdata.get("user_facts", {})

        counts_source["karpathy_graph_db.episodic_memory"] = len(ep_list)
        counts_source["karpathy_graph_db.knowledge_nodes"] = len(nodes_dict)
        counts_source["karpathy_graph_db.knowledge_edges"] = len(edges_list)
        counts_source["karpathy_graph_db.user_facts"] = len(facts_dict)

        for ep in ep_list:
            cur_out.execute(
                """INSERT INTO unified_episodic_memory
                   (timestamp, role_or_tool, user_input, assistant_reply, thought_process, importance, source_db)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    ep.get("timestamp", ""),
                    ep.get("tool_used", "turn"),
                    ep.get("user_input", ""),
                    ep.get("assistant_reply", ""),
                    ep.get("thought_process", ""),
                    int(ep.get("importance", 5)),
                    "karpathy_graph_db.json",
                ),
            )

        for nid, nval in nodes_dict.items():
            cur_out.execute(
                "INSERT OR REPLACE INTO unified_knowledge_nodes VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    nid,
                    nval.get("title", nid),
                    nval.get("category", "geral"),
                    nval.get("summary", ""),
                    nval.get("file_path", ""),
                    nval.get("updated_at", ""),
                    "karpathy_graph_db.json",
                ),
            )

        for ed in edges_list:
            cur_out.execute(
                "INSERT INTO unified_knowledge_edges (source_id, target_id, relation, weight, source_db) VALUES (?, ?, ?, ?, ?)",
                (
                    ed.get("source") or ed.get("source_slug") or ed.get("from") or "",
                    ed.get("target") or ed.get("target_slug") or ed.get("to") or "",
                    ed.get("relation", "relacionado_a"),
                    float(ed.get("weight", 1.0)),
                    "karpathy_graph_db.json",
                ),
            )

        for fk, fv in facts_dict.items():
            if isinstance(fv, dict):
                cur_out.execute(
                    "INSERT OR REPLACE INTO unified_user_facts VALUES (?, ?, ?, ?, ?)",
                    (fk, fv.get("value", ""), fv.get("category", "geral"), "karpathy_graph_db.json", fv.get("updated_at", "")),
                )

    # Migra jarvis_memory.json
    if jarvis_mem_json.exists():
        m_list = json.loads(jarvis_mem_json.read_text(encoding="utf-8"))
        counts_source["jarvis_memory.messages"] = len(m_list)
        for m in m_list:
            role = m.get("role", "user")
            content = m.get("content", "")
            cur_out.execute(
                """INSERT INTO unified_episodic_memory
                   (timestamp, role_or_tool, user_input, assistant_reply, thought_process, importance, source_db)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    role,
                    content if role == "user" else "",
                    content if role != "user" else "",
                    "short_term_history",
                    3,
                    "jarvis_memory.json",
                ),
            )

    conn_out.commit()

    counts_migrated = {
        "unified_user_facts": cur_out.execute("SELECT COUNT(*) FROM unified_user_facts").fetchone()[0],
        "unified_autonomous_discoveries": cur_out.execute("SELECT COUNT(*) FROM unified_autonomous_discoveries").fetchone()[0],
        "unified_knowledge_nodes": cur_out.execute("SELECT COUNT(*) FROM unified_knowledge_nodes").fetchone()[0],
        "unified_knowledge_edges": cur_out.execute("SELECT COUNT(*) FROM unified_knowledge_edges").fetchone()[0],
        "unified_episodic_memory": cur_out.execute("SELECT COUNT(*) FROM unified_episodic_memory").fetchone()[0],
    }
    integ = cur_out.execute("PRAGMA integrity_check;").fetchone()[0]
    conn_out.close()

    zero_loss = (
        counts_migrated["unified_autonomous_discoveries"] == counts_source["knowledge_graph.autonomous_discoveries"]
        and counts_migrated["unified_knowledge_nodes"] == counts_source["karpathy_graph_db.knowledge_nodes"]
        and counts_migrated["unified_knowledge_edges"] == counts_source["karpathy_graph_db.knowledge_edges"]
        and counts_migrated["unified_episodic_memory"]
        == (counts_source["karpathy_graph_db.episodic_memory"] + counts_source["jarvis_memory.messages"])
        and counts_migrated["unified_user_facts"] >= max(
            counts_source["rafael_consciousness.user_facts"], counts_source["karpathy_graph_db.user_facts"]
        )
        and integ.lower() == "ok"
    )

    return {
        "zero_loss_verified": zero_loss,
        "staging_db_path": str(staging_db),
        "staging_integrity": integ,
        "counts_source": counts_source,
        "counts_migrated": counts_migrated,
    }


def test_rollback_sandbox(root_dir: Path = PROJECT_ROOT) -> Dict[str, Any]:
    """
    Testa o ciclo completo Backup -> Corrupção/Alteração -> Rollback -> Verificação SHA-256
    em um diretório sandbox temporário, sem tocar nos bancos originais.
    """
    with tempfile.TemporaryDirectory(prefix="jarvis_rollback_test_") as tmp:
        tmp_path = Path(tmp)
        sandbox_root = tmp_path / "workspace"
        sandbox_backups = tmp_path / "backups"

        # 1. Copia os bancos reais para o sandbox
        for rel_path, _ in CORE_DATABASES + AUX_STATE_FILES:
            src = root_dir / rel_path
            if src.exists():
                dst = sandbox_root / rel_path
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

        # 2. Cria backup atômico do sandbox
        manifest = create_atomic_backup(root_dir=sandbox_root, backup_root=sandbox_backups, tag="sandbox_test")
        backup_dir = Path(manifest["backup_dir"])

        # 3. Corrompe/modifica os arquivos no sandbox
        for rel_path, db_type in CORE_DATABASES:
            f = sandbox_root / rel_path
            if f.exists():
                if db_type == "sqlite":
                    conn = sqlite3.connect(str(f))
                    tables = [
                        r[0]
                        for r in conn.execute(
                            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
                        ).fetchall()
                    ]
                    for t in tables:
                        conn.execute(f"DELETE FROM [{t}];")
                    conn.commit()
                    conn.close()
                else:
                    f.write_text("CORRUPTED_DATA", encoding="utf-8")

        corrupted_check = verify_all_databases(sandbox_root)

        # 4. Executa rollback a partir do backup
        rb_result = rollback_from_backup(backup_dir=backup_dir, target_root=sandbox_root)

        # 5. Verifica se todos os registros e hashes voltaram a 100% do estado original
        post_check = verify_all_databases(sandbox_root)
        records_match = True
        for rel_path, meta in manifest["files"].items():
            restored_info = inspect_database_file(sandbox_root / rel_path, meta["db_type"])
            if restored_info["total_records"] != meta["total_records"] or not restored_info["valid"]:
                records_match = False

        return {
            "sandbox_rollback_passed": post_check["all_valid"] and records_match,
            "corrupted_detected_properly": not corrupted_check["all_valid"],
            "rollback_status": rb_result["status"],
            "restored_files_count": len(rb_result["restored_files"]),
        }


if __name__ == "__main__":
    v = verify_all_databases()
    b = create_atomic_backup()
    m = plan_and_dryrun_migration()
    r = test_rollback_sandbox()
    print(
        json.dumps(
            {
                "integrity": v["all_valid"],
                "backup_dir": b["backup_dir"],
                "zero_loss_migration_dryrun": m["zero_loss_verified"],
                "sandbox_rollback_passed": r["sandbox_rollback_passed"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
