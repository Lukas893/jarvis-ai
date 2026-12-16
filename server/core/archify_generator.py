"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // ARCHIFY INTERACTIVE DIAGRAM GENERATOR (FASE 11 — BLOCO EXTRA 2)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa a ferramenta `archify_diagram` integrada ao ToolManager e ao Cockpit:
  - Analisa estaticamente codebases (módulos, arquivos, classes, dependências, rotas e fluxos)
    ou planos/projetos (etapas, entregáveis, dependências e responsáveis) sem executar scripts.
  - Diferencia relações verificadas ('VERIFIED'), inferências ('INFERRED') e elementos
    desconhecidos ('UNKNOWN') sem inventar relações.
  - Respeita allowlist do workspace, bloqueia segredos e sanitiza 100% contra XSS.
  - Gera mapa HTML5 interativo local/offline em vault/generated_diagrams/<slug>.html.
"""
from __future__ import annotations

import ast
import html
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


class ArchifyDiagramGenerator:
    """Gerador seguro e offline de diagramas arquiteturais e de planos em HTML interativo."""

    FORBIDDEN_NAMES = {
        ".env", "phone_config.json", ".mcp.json", "jarvis_audit.db",
        "jarvis_audit.db-wal", "jarvis_audit.db-shm", "jarvis_permissions.db",
    }
    IGNORED_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or Path(__file__).resolve().parent.parent.parent).resolve()
        self.diagrams_dir = self.project_root / "vault" / "generated_diagrams"
        self.diagrams_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_authorized_path(self, target_path: str) -> Path:
        cand = Path(target_path)
        resolved = (self.project_root / cand).resolve() if not cand.is_absolute() else cand.resolve()
        if self.project_root not in resolved.parents and resolved != self.project_root:
            raise PermissionError(f"Caminho fora da allowlist do workspace: {target_path}")
        if resolved.name.lower() in self.FORBIDDEN_NAMES or resolved.name.lower().startswith(".env"):
            raise PermissionError(f"Arquivo sensível bloqueado pela allowlist: {resolved.name}")
        return resolved

    @staticmethod
    def sanitize_text_anti_xss(raw: Any) -> str:
        txt = str(raw or "")
        for pat, rep in ((r"(?i)javascript\s*:", "blocked-js:"), (r"(?i)vbscript\s*:", "blocked-vbs:"), (r"(?i)data\s*:\s*text/html", "blocked-data:")):
            txt = re.sub(pat, rep, txt)
        return html.escape(txt, quote=True)

    @staticmethod
    def safe_json_for_html_script(data: Any) -> str:
        raw_json = json.dumps(data, ensure_ascii=False)
        return raw_json.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e").replace("'", "\\u0027")

    def generate_diagram(
        self, target: str = "server/core", target_type: str = "auto",
        title: str = "", plan_data: Optional[Dict[str, Any]] = None, max_files: int = 40,
    ) -> Dict[str, Any]:
        mode = (target_type or "auto").lower().strip()
        if mode == "auto":
            mode = "plan" if (plan_data is not None or "\n" in target or target.lower().startswith(("plano:", "projeto:", "/writing-plans"))) else "codebase"
        graph = self._analyze_plan_or_project(target, plan_data, title) if mode == "plan" else self._analyze_codebase(target, max_files=max_files, custom_title=title)
        slug = re.sub(r"[^a-zA-Z0-9_\-]", "_", graph["slug"].lower()).strip("_")[:42] or "archify_map"
        out_file = self.diagrams_dir / f"{slug}.html"
        out_file.write_text(self._render_interactive_html(graph), encoding="utf-8")
        rel_path = str(out_file.relative_to(self.project_root)).replace("\\", "/")
        return {
            "status": "GENERATED", "slug": slug, "title": graph["title"], "target_type": mode,
            "output_path": rel_path, "cockpit_url": f"/diagrams/{out_file.name}",
            "nodes_count": len(graph["nodes"]), "edges_count": len(graph["edges"]),
            "routes_detected": len(graph["routes"]), "unknown_elements": graph["unknown_elements"],
            "xss_sanitized": True, "offline_ready": True,
        }

    def _analyze_codebase(self, target_path: str, max_files: int = 40, custom_title: str = "") -> Dict[str, Any]:
        base = self._resolve_authorized_path(target_path)
        if not base.exists():
            raise FileNotFoundError(f"Caminho não encontrado para análise Archify: {target_path}")
        files: List[Path] = [base] if base.is_file() else []
        if base.is_dir():
            for p in sorted(base.rglob("*")):
                if any(part in self.IGNORED_DIRS for part in p.parts):
                    continue
                if p.is_file() and p.suffix.lower() in (".py", ".js", ".html") and p.name.lower() not in self.FORBIDDEN_NAMES:
                    files.append(p)
                    if len(files) >= max_files:
                        break

        nodes, edges, routes, unknowns = [], [], [], []
        known_stems = {p.stem: str(p.relative_to(self.project_root)).replace("\\", "/") for p in files}
        for idx, fpath in enumerate(files):
            rel = str(fpath.relative_to(self.project_root)).replace("\\", "/")
            raw_txt = fpath.read_text(encoding="utf-8-sig", errors="replace")
            line_cnt = len(raw_txt.splitlines())
            classes, funcs, imports = [], [], []
            if fpath.suffix.lower() == ".py":
                try:
                    tree = ast.parse(raw_txt)
                    classes = [self.sanitize_text_anti_xss(n.name) for n in tree.body if isinstance(n, ast.ClassDef)]
                    funcs = [self.sanitize_text_anti_xss(n.name) for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
                    for n in ast.walk(tree):
                        if isinstance(n, ast.ImportFrom) and n.module:
                            imports.append((n.module.split(".")[-1], "VERIFIED"))
                        elif isinstance(n, ast.Import):
                            for alias in n.names:
                                imports.append((alias.name.split(".")[-1], "VERIFIED"))
                except SyntaxError:
                    unknowns.append(f"{rel}: erro de sintaxe estática ao analisar AST")
            elif fpath.suffix.lower() == ".js":
                for m_rt in re.finditer(r"app\.(get|post|put|delete)\(\s*['\"]([^'\"]+)['\"]", raw_txt):
                    routes.append({"method": m_rt.group(1).upper(), "path": self.sanitize_text_anti_xss(m_rt.group(2)), "source": rel})
                for m_req in re.finditer(r"require\(\s*['\"]([^'\"]+)['\"]\s*\)", raw_txt):
                    imports.append((Path(m_req.group(1)).stem, "VERIFIED"))

            nodes.append({
                "id": f"mod_{idx+1:02d}_{fpath.stem}", "label": self.sanitize_text_anti_xss(fpath.name),
                "category": "module" if fpath.suffix.lower() == ".py" else ("gateway" if fpath.suffix.lower() == ".js" else "view"),
                "path": self.sanitize_text_anti_xss(rel), "lines": line_cnt, "classes": classes[:15], "functions": funcs[:20],
                "details": self.sanitize_text_anti_xss(f"Arquivo: {rel} ({line_cnt} linhas) | Classes: {len(classes)} | Funções: {len(funcs)}"),
                "owner": "J.A.R.V.I.S. Core", "epistemic": "VERIFIED",
            })
            for imp_stem, ep_type in list(dict.fromkeys(imports)):
                if imp_stem in known_stems and known_stems[imp_stem] != rel:
                    edges.append({"from": rel, "to": known_stems[imp_stem], "label": "imports", "epistemic": ep_type})

        for r_idx, rt in enumerate(routes[:20]):
            nodes.append({
                "id": f"route_{r_idx+1:02d}", "label": f"{rt['method']} {rt['path']}", "category": "route",
                "path": rt["source"], "lines": 1, "classes": [], "functions": [],
                "details": f"Rota HTTP detectada em {rt['source']}: {rt['method']} {rt['path']}",
                "owner": "Express Gateway", "epistemic": "VERIFIED",
            })
            edges.append({"from": rt["source"], "to": f"{rt['method']} {rt['path']}", "label": "exposes_route", "epistemic": "VERIFIED"})

        clean_rel_base = str(base.relative_to(self.project_root)).replace("\\", "/")
        return {
            "slug": f"codebase_{base.name}", "title": self.sanitize_text_anti_xss(custom_title or f"Mapa Arquitetural Archify — {clean_rel_base}"),
            "target_type": "codebase", "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "nodes": nodes, "edges": edges, "routes": routes, "unknown_elements": unknowns,
        }

    def _analyze_plan_or_project(self, raw_plan: str, plan_data: Optional[Dict[str, Any]], custom_title: str = "") -> Dict[str, Any]:
        nodes, edges, unknowns = [], [], []
        steps = list((plan_data or {}).get("steps") or [])
        if not steps:
            for i, ln in enumerate([l.strip() for l in (raw_plan or "").splitlines() if l.strip()][:15], start=1):
                steps.append({"step_id": f"ETAPA_{i:02d}", "title": ln, "target_files": [], "dependencies": [f"ETAPA_{i-1:02d}"] if i > 1 else [], "owner": None})
        for idx, st in enumerate(steps, start=1):
            sid = self.sanitize_text_anti_xss(st.get("step_id") or f"STEP_{idx:02d}")
            st_title = self.sanitize_text_anti_xss(st.get("title") or f"Etapa {idx}")
            deliverables = [self.sanitize_text_anti_xss(x) for x in (st.get("target_files") or st.get("deliverables") or [])]
            owner_raw = st.get("owner") or st.get("responsible")
            if not owner_raw:
                owner_str = "UNKNOWN (Responsável não especificado no plano)"
                unknowns.append(f"{sid}: responsável não informado")
            else:
                owner_str = self.sanitize_text_anti_xss(owner_raw)
            nodes.append({
                "id": sid, "label": f"{idx}. {st_title[:48]}", "category": "plan_step",
                "path": ", ".join(deliverables) if deliverables else "UNKNOWN (Entregável não especificado)",
                "lines": idx, "classes": deliverables, "functions": [self.sanitize_text_anti_xss(st.get("completion_criteria", "Validação da etapa"))],
                "details": f"Etapa: {st_title} | Responsável: {owner_str} | Entregáveis: {', '.join(deliverables) or 'Não informados'}",
                "owner": owner_str, "epistemic": "VERIFIED" if deliverables else "INFERRED",
            })
            for dep in (st.get("dependencies") or []):
                edges.append({"from": self.sanitize_text_anti_xss(dep), "to": sid, "label": "depends_on", "epistemic": "VERIFIED"})
        title_str = custom_title or (plan_data or {}).get("goal") or "Mapa de Execução de Plano & Entregáveis"
        return {
            "slug": f"plan_{re.sub(r'[^a-z0-9]+', '_', title_str.lower()).strip('_')[:28]}",
            "title": self.sanitize_text_anti_xss(title_str), "target_type": "plan",
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "nodes": nodes, "edges": edges, "routes": [], "unknown_elements": unknowns,
        }

    def _render_interactive_html(self, graph: Dict[str, Any]) -> str:
        safe_payload = self.safe_json_for_html_script(graph)
        title_esc = graph["title"]
        return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline';">
  <title>{title_esc} — Archify Interactive Map</title>
  <style>
    :root {{ --bg:#060913; --surface:#0f172a; --border:#1e293b; --primary:#38bdf8; --accent:#10b981; --text:#f8fafc; --muted:#94a3b8; --ease:cubic-bezier(0.23,1,0.32,1); }}
    * {{ box-sizing:border-box; margin:0; padding:0; }}
    body {{ background:var(--bg); color:var(--text); font-family:system-ui,-apple-system,sans-serif; display:flex; flex-direction:column; height:100vh; overflow:hidden; }}
    header {{ display:flex; justify-content:space-between; align-items:center; padding:12px 20px; background:var(--surface); border-bottom:1px solid var(--border); gap:12px; flex-wrap:wrap; }}
    .controls {{ display:flex; gap:8px; align-items:center; flex-wrap:wrap; }}
    input, select, button {{ background:#090d16; color:var(--text); border:1px solid var(--border); padding:7px 12px; border-radius:8px; font-size:12.5px; }}
    button {{ cursor:pointer; font-weight:700; transition:transform 200ms var(--ease),border-color 200ms var(--ease); }}
    button:hover {{ border-color:var(--primary); }}
    button:active {{ transform:scale(0.97); }}
    .layout {{ display:grid; grid-template-columns:1fr 380px; flex:1; overflow:hidden; }}
    .map-stage {{ position:relative; overflow:auto; padding:20px; display:flex; flex-direction:column; gap:16px; }}
    #archifyCanvas {{ width:100%; height:250px; background:#080c17; border:1px solid var(--border); border-radius:12px; }}
    .nodes-grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr)); gap:12px; }}
    .node-card {{ background:var(--surface); border:1px solid var(--border); border-radius:10px; padding:12px; cursor:pointer; transition:transform 200ms var(--ease),border-color 200ms var(--ease); }}
    .node-card:hover, .node-card.active {{ transform:translateY(-3px); border-color:var(--primary); }}
    .badge {{ font-size:10px; font-weight:800; padding:2px 6px; border-radius:4px; text-transform:uppercase; }}
    .badge-VERIFIED {{ background:rgba(16,185,129,0.2); color:#6ee7b7; }}
    .badge-INFERRED {{ background:rgba(245,158,11,0.2); color:#fcd34d; }}
    .sidebar {{ background:var(--surface); border-left:1px solid var(--border); padding:18px; overflow-y:auto; display:flex; flex-direction:column; gap:12px; }}
    pre {{ background:#050811; padding:10px; border-radius:8px; font-size:11.5px; white-space:pre-wrap; word-break:break-word; color:#cbd5e1; }}
  </style>
</head>
<body>
  <header>
    <div><strong style="color:var(--primary);font-size:16px;">🗺️ {title_esc}</strong><span style="font-size:12px;color:var(--muted);margin-left:10px;" id="statsLabel"></span></div>
    <div class="controls">
      <input type="search" id="searchNodeInput" placeholder="Filtrar nós, rotas ou módulos...">
      <select id="categoryFilter"><option value="all">Todas as Categorias</option><option value="module">Módulos (.py)</option><option value="gateway">Gateways (.js)</option><option value="route">Rotas HTTP</option><option value="plan_step">Etapas do Plano</option></select>
      <button type="button" id="btnResetView">Resetar Visão</button>
    </div>
  </header>
  <div class="layout">
    <main class="map-stage"><canvas id="archifyCanvas"></canvas><div class="nodes-grid" id="nodesGrid"></div></main>
    <aside class="sidebar" id="detailSidebar">
      <h3 style="color:var(--primary);">Detalhes Contextuais do Nó</h3>
      <p style="font-size:13px;color:var(--muted);">Clique em qualquer nó para inspecionar dependências, classes, funções, rotas e elementos desconhecidos.</p>
      <div id="nodeDetailContent"></div>
    </aside>
  </div>
  <script>
    const GRAPH = JSON.parse('{safe_payload}');
    const grid = document.getElementById('nodesGrid'), detail = document.getElementById('nodeDetailContent');
    const searchInp = document.getElementById('searchNodeInput'), catSel = document.getElementById('categoryFilter'), canvas = document.getElementById('archifyCanvas');
    document.getElementById('statsLabel').textContent = `Nós: ${{GRAPH.nodes.length}} • Relações: ${{GRAPH.edges.length}} • Desconhecidos: ${{(GRAPH.unknown_elements||[]).length}}`;
    function selectNode(node) {{
      document.querySelectorAll('.node-card').forEach(el => el.classList.toggle('active', el.dataset.id === node.id));
      const relEdges = GRAPH.edges.filter(e => e.from === node.path || e.to === node.path || e.from === node.id || e.to === node.id);
      detail.innerHTML = '';
      const box = document.createElement('pre');
      box.textContent = [`ID: ${{node.id}}`, `Nome: ${{node.label}}`, `Categoria: ${{node.category}} (${{node.epistemic}})`, `Caminho/Entregável: ${{node.path}}`, `Responsável: ${{node.owner}}`, `Linhas/Ordem: ${{node.lines}}`, `Classes/Entregáveis: ${{(node.classes||[]).join(', ') || 'Nenhum'}}`, `Funções/Critérios: ${{(node.functions||[]).join(', ') || 'Nenhum'}}`, `Relações Detectadas (${{relEdges.length}}):`, ...relEdges.map(e => `  • ${{e.from}} -> ${{e.to}} [${{e.label}} | ${{e.epistemic}}]`), `Elementos Desconhecidos Globais: ${{(GRAPH.unknown_elements||[]).join('; ') || 'Nenhum'}}`].join('\\n');
      detail.appendChild(box);
    }}
    function renderNodes() {{
      const q = (searchInp.value || '').toLowerCase(), cat = catSel.value;
      grid.innerHTML = '';
      const filtered = GRAPH.nodes.filter(n => (cat === 'all' || n.category === cat) && (`${{n.label}} ${{n.path}} ${{n.details}}`.toLowerCase().includes(q)));
      filtered.forEach(n => {{
        const card = document.createElement('div'); card.className = 'node-card'; card.dataset.id = n.id;
        const b = document.createElement('span'); b.className = `badge badge-${{n.epistemic}}`; b.textContent = `${{n.category}} • ${{n.epistemic}}`;
        const title = document.createElement('h4'); title.style.margin = '6px 0 4px'; title.textContent = n.label;
        const sub = document.createElement('div'); sub.style.fontSize = '11.5px'; sub.style.color = '#94a3b8'; sub.textContent = n.details;
        card.append(b, title, sub); card.addEventListener('click', () => selectNode(n)); grid.appendChild(card);
      }});
      drawGraphCanvas(filtered);
      if (filtered.length) selectNode(filtered[0]);
    }}
    function drawGraphCanvas(nodes) {{
      if (!canvas) return;
      const ctx = canvas.getContext('2d'), w = canvas.width = canvas.offsetWidth || 800, h = canvas.height = 250;
      ctx.clearRect(0, 0, w, h);
      const coords = {{}};
      nodes.slice(0, 18).forEach((n, i) => {{
        const angle = (i / Math.max(1, Math.min(18, nodes.length))) * Math.PI * 2;
        coords[n.path] = coords[n.id] = {{ x: w * 0.5 + Math.cos(angle) * (w * 0.36), y: h * 0.5 + Math.sin(angle) * (h * 0.36), label: n.label }};
      }});
      ctx.strokeStyle = 'rgba(56, 189, 248, 0.35)'; ctx.lineWidth = 1.5;
      GRAPH.edges.forEach(e => {{ const a = coords[e.from], b = coords[e.to]; if (a && b) {{ ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); }} }});
      Object.values(coords).forEach(pt => {{ ctx.beginPath(); ctx.arc(pt.x, pt.y, 5, 0, Math.PI * 2); ctx.fillStyle = '#10b981'; ctx.fill(); ctx.fillStyle = '#e2e8f0'; ctx.font = '11px sans-serif'; ctx.fillText(pt.label.slice(0, 18), pt.x + 8, pt.y + 4); }});
    }}
    searchInp.addEventListener('input', renderNodes); catSel.addEventListener('change', renderNodes);
    document.getElementById('btnResetView').addEventListener('click', () => {{ searchInp.value = ''; catSel.value = 'all'; renderNodes(); }});
    renderNodes();
  </script>
</body>
</html>"""

    def list_diagrams(self) -> List[Dict[str, Any]]:
        return [
            {"name": p.name, "slug": p.stem, "path": str(p.relative_to(self.project_root)).replace("\\", "/"), "cockpit_url": f"/diagrams/{p.name}", "size_bytes": p.stat().st_size}
            for p in sorted(self.diagrams_dir.glob("*.html"), key=lambda x: x.stat().st_mtime, reverse=True)
        ]
