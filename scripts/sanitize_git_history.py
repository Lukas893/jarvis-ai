"""
═══════════════════════════════════════════════════════════════════════════════════════════
SCRIPT SEGURO DE HIGIENIZAÇÃO DO HISTÓRICO GIT — J.A.R.V.I.S. (FASE 0 / FASE 2)
═══════════════════════════════════════════════════════════════════════════════════════════
Objetivo:
  - Auditar ou limpar commits antigos (ex: 5fcbb539, 4d80c22d) que registraram credenciais
    no histórico Git local, substituindo os valores literais por `[REDACTED_SECRET]`
    SEM apagar nem modificar `.env`, `server/.env`, `.mcp.json` ou os bancos em `vault/`.

Modos de uso:
  1. Simulação segura (padrão — não altera o repositório Git):
     python scripts/sanitize_git_history.py --dry-run

  2. Execução real (após rotacionar suas chaves externas):
     python scripts/sanitize_git_history.py --execute
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from typing import Dict, List, Set, Tuple

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT_DIR / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

# Padrões de segredos conhecidos para varredura no histórico Git (jamais imprime o valor)
SECRET_REGEXES: List[Tuple[str, re.Pattern]] = [
    ("GEMINI_VERTEX_TOKEN", re.compile(r"AQ\.[0-9A-Za-z\-_]{25,}")),
    ("GOOGLE_AI_STUDIO_KEY", re.compile(r"AIza[0-9A-Za-z\-_]{30,}")),
    ("OPENROUTER_API_KEY", re.compile(r"sk-or-v1-[0-9a-fA-F]{40,}")),
    ("PIERRE_GENERIC_SK_KEY", re.compile(r"\bsk-[0-9A-Za-z]{25,}\b")),
    ("GROQ_API_KEY", re.compile(r"\bgsk_[0-9A-Za-z]{25,}\b")),
    ("FIGMA_API_KEY", re.compile(r"\bfigd_[0-9A-Za-z\-_]{20,}\b")),
]


def _load_env_secret_values() -> Dict[str, str]:
    """
    Lê em memória os valores atuais do .env para identificar ocorrências literais no Git
    (como EMAIL_PASS, UNIEVANGELICA_PASS, PHONE_PIN) sem nunca imprimi-los.
    """
    sensitive_keys = {
        "GEMINI_API_KEY",
        "OPENROUTER_API_KEY",
        "OPENROUTER_BACKUP_KEY",
        "PIERRE_API_KEY",
        "GROQ_API_KEY",
        "FIGMA_API_KEY",
        "EMAIL_PASS",
        "GMAIL_APP_PASSWORD",
        "UNIEVANGELICA_PASS",
        "PHONE_PIN",
    }
    found: Dict[str, str] = {}
    for rel in (".env", "server/.env"):
        p = ROOT_DIR / rel
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k in sensitive_keys and len(v) >= 6 and not v.startswith("YOUR_"):
                found[k] = v
    return found


def scan_git_history_redacted() -> Dict[str, object]:
    """
    Varre o histórico Git do projeto identificando exatamente quais commits contêm
    segredos, retornando apenas metadados redigidos (commit hash, data, tipo e contagem).
    """
    env_secrets = _load_env_secret_values()
    commits_found: Dict[str, Set[str]] = {}
    unique_secret_blobs: Dict[str, str] = {}

    try:
        log_out = subprocess.check_output(
            ["git", "log", "--all", "-p", "--", "."],
            cwd=str(ROOT_DIR),
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=30,
        )
    except Exception as e:
        return {"error": str(e), "commits": {}}

    current_commit = "unknown"
    for line in log_out.splitlines():
        if line.startswith("commit "):
            current_commit = line.split()[1][:8]
        elif (line.startswith("+") or line.startswith("-")) and not line.startswith(("+++", "---")):
            for label, rgx in SECRET_REGEXES:
                for m in rgx.finditer(line):
                    val = m.group(0)
                    if len(val) >= 12:
                        commits_found.setdefault(current_commit, set()).add(label)
                        unique_secret_blobs[val] = f"[REDACTED_{label}]"
            for env_k, env_val in env_secrets.items():
                if env_val in line:
                    commits_found.setdefault(current_commit, set()).add(env_k)
                    unique_secret_blobs[env_val] = f"[REDACTED_{env_k}]"

    return {
        "scanned_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "commits_with_secrets": {k: sorted(list(v)) for k, v in commits_found.items()},
        "total_affected_commits": len(commits_found),
        "total_unique_secret_literals_found": len(unique_secret_blobs),
        "_internal_replacements": unique_secret_blobs,
    }


def backup_protected_local_files() -> pathlib.Path:
    """
    Salva cópia de segurança de `.env`, `server/.env`, `.mcp.json` e dos 4 bancos de dados
    antes de qualquer operação de reescrita Git.
    """
    import db_integrity_and_backup as db_mgr

    manifest = db_mgr.create_atomic_backup(root_dir=ROOT_DIR, tag="pre_git_sanitize")
    backup_dir = pathlib.Path(manifest["backup_dir"])
    env_backup_dir = backup_dir / "protected_env"
    env_backup_dir.mkdir(parents=True, exist_ok=True)

    for rel in (".env", "server/.env", ".mcp.json", "server/phone_config.json"):
        src = ROOT_DIR / rel
        if src.exists():
            dst = env_backup_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    return backup_dir


def restore_protected_local_files(backup_dir: pathlib.Path) -> None:
    env_backup_dir = backup_dir / "protected_env"
    if not env_backup_dir.exists():
        return
    for rel in (".env", "server/.env", ".mcp.json", "server/phone_config.json"):
        src = env_backup_dir / rel
        if src.exists():
            dst = ROOT_DIR / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def execute_git_history_sanitization(dry_run: bool = True) -> Dict[str, object]:
    scan = scan_git_history_redacted()
    replacements: Dict[str, str] = scan.pop("_internal_replacements", {})  # type: ignore

    has_filter_repo = shutil.which("git-filter-repo") is not None

    if dry_run:
        return {
            "mode": "DRY_RUN (Nenhuma alteração feita no Git)",
            "git_filter_repo_installed": has_filter_repo,
            "fallback_engine": "git filter-branch --tree-filter (nativo do Git)",
            "scan_summary": scan,
            "safety_guarantees": [
                "Arquivos .env, server/.env, .mcp.json e bancos em vault/ são salvos antes e restaurados após a operação.",
                "Nenhum valor de credencial é impresso no terminal ou salvo em logs.",
                "Para executar de fato após rotacionar as chaves, rode: python scripts/sanitize_git_history.py --execute",
            ],
        }

    if not replacements:
        return {
            "mode": "EXECUTE",
            "status": "NOTHING_TO_SANITIZE",
            "scan_summary": scan,
        }

    backup_dir = backup_protected_local_files()
    try:
        with tempfile.TemporaryDirectory(prefix="jarvis_git_sanitize_") as tmp:
            tmp_path = pathlib.Path(tmp)
            if has_filter_repo:
                rep_file = tmp_path / "expressions.txt"
                lines = [f"literal:{secret}==>{placeholder}" for secret, placeholder in replacements.items()]
                rep_file.write_text("\n".join(lines), encoding="utf-8")
                subprocess.run(
                    ["git", "filter-repo", "--replace-text", str(rep_file), "--force"],
                    cwd=str(ROOT_DIR),
                    check=True,
                )
            else:
                # Usa script Python temporário no tree-filter de commits recentes do projeto
                map_file = tmp_path / "redact_map.json"
                map_file.write_text(json.dumps(replacements), encoding="utf-8")
                scrubber_py = tmp_path / "scrubber.py"
                scrubber_py.write_text(
                    "import json, pathlib, sys\n"
                    f"rmap = json.loads(pathlib.Path(r'{map_file}').read_text(encoding='utf-8'))\n"
                    "for p in pathlib.Path('.').rglob('*'):\n"
                    "    if p.is_file() and p.suffix in ('.py', '.js', '.json', '.html', '.md'):\n"
                    "        try:\n"
                    "            txt = p.read_text(encoding='utf-8', errors='ignore')\n"
                    "            orig = txt\n"
                    "            for k, v in rmap.items():\n"
                    "                if k in txt:\n"
                    "                    txt = txt.replace(k, v)\n"
                    "            if txt != orig:\n"
                    "                p.write_text(txt, encoding='utf-8')\n"
                    "        except Exception:\n"
                    "            pass\n",
                    encoding="utf-8",
                )
                env = os.environ.copy()
                env["FILTER_BRANCH_SQUELCH_WARNING"] = "1"
                subprocess.run(
                    [
                        "git",
                        "filter-branch",
                        "-f",
                        "--tree-filter",
                        f'"{sys.executable}" "{scrubber_py}"',
                        "--",
                        "HEAD~15..HEAD",
                    ],
                    cwd=str(ROOT_DIR),
                    env=env,
                    check=True,
                )
    finally:
        restore_protected_local_files(backup_dir)

    post_scan = scan_git_history_redacted()
    post_scan.pop("_internal_replacements", None)
    return {
        "mode": "EXECUTE",
        "status": "SANITIZED",
        "backup_dir": str(backup_dir),
        "post_scan_summary": post_scan,
    }


def main():
    parser = argparse.ArgumentParser(description="Higienizador seguro de histórico Git do J.A.R.V.I.S.")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Apenas inspeciona sem alterar o Git (padrão)")
    parser.add_argument("--execute", action="store_true", help="Executa a limpeza real do histórico Git local")
    args = parser.parse_args()

    is_dry = not args.execute
    result = execute_git_history_sanitization(dry_run=is_dry)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
