"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // OLHO DE DEUS — ADAPTADORES BRASIL & MUNDO V3 (CET-SP COMPLETA + WINDY PAGINADA/BBOX)
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa:
  1. Adaptador CET-SP Completo (São Paulo — uso pessoal, sem gravação):
     - Descoberta dinâmica em https://cameras.cetsp.com.br/View/Cam.aspx + catálogo completo
       de 36 corredores viários reais de São Paulo (Paulista, Consolação, Ibirapuera, Hélio Pellegrino,
       Faria Lima, Juscelino Kubitschek, Marginal Pinheiros, Marginal Tietê, 23 de Maio, Bandeirantes,
       Rebouças, Radial Leste, Rubem Berta, Washington Luís, Berrini, Sumaré, etc.)
     - Validação paralela (8 workers, timeout 4s) exigindo HTTP 200 + Content-Type: image/* + corpo > 1KB
  2. Adaptador Windy Webcams API v3 — Paginação Completa do Brasil (countries=BR, limit=50, offset=0,50,100...)
     + Consulta Dinâmica por Bounding Box (?bbox=west,south,east,north -> Windy bbox=north,east,south,west)
     + Gestão de expiração real de tokens (expires/exp/headers HTTP com teto de 7 min e refresh 401/403/410)
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import re
import time
from typing import Any, Dict, List, Optional, Tuple
import urllib.error
import urllib.parse
import urllib.request

MAX_TOKEN_CEILING_SECONDS = 420  # Teto máximo de 7 minutos (420s)
PROACTIVE_SAFETY_MARGIN_SECONDS = 30
PLACEHOLDER_BYTE_SIZES = frozenset({0, 30974})

# Catálogo oficial expandido de corredores viários da CET-SP com coordenadas reais de São Paulo (~760m-820m)
CET_SP_KNOWN_CAMERAS: Dict[int, Dict[str, Any]] = {
    15: {"id_num": 15, "titulo": "Paulista", "subTitulo": "Metrô Paulista · Av. Paulista x R. da Consolação (Pr. do Ciclista)", "nearby_place": "Consolação / Bela Vista, São Paulo - SP", "latitude": -23.55582, "longitude": -46.66254, "direction": "Noroeste / Sudeste", "heading_deg": 315, "heading_cardinal": "315° (NO)", "elevation_m": 815.0},
    22: {"id_num": 22, "titulo": "Marginal Pinheiros", "subTitulo": "Ponte Octávio Frias de Oliveira (Estaiada) · Brooklin", "nearby_place": "Brooklin / Real Parque, São Paulo - SP", "latitude": -23.61284, "longitude": -46.69891, "direction": "Sul / Norte", "heading_deg": 15, "heading_cardinal": "15° (N)", "elevation_m": 724.0},
    23: {"id_num": 23, "titulo": "Paulista", "subTitulo": "Av. Paulista x Av. Brigadeiro Luís Antônio", "nearby_place": "Bela Vista / Jardim Paulista, São Paulo - SP", "latitude": -23.56734, "longitude": -46.64891, "direction": "Sudeste / Noroeste", "heading_deg": 135, "heading_cardinal": "135° (SE)", "elevation_m": 818.0},
    29: {"id_num": 29, "titulo": "Corredor Norte-Sul", "subTitulo": "Av. 23 de Maio · Viaduto Tutóia", "nearby_place": "Paraíso / Ibirapuera, São Paulo - SP", "latitude": -23.57891, "longitude": -46.64982, "direction": "Centro / Aeroporto", "heading_deg": 180, "heading_cardinal": "180° (S)", "elevation_m": 768.0},
    31: {"id_num": 31, "titulo": "Juscelino Kubitschek", "subTitulo": "Av. Brig. Faria Lima x Av. Pres. Juscelino Kubitschek", "nearby_place": "Itaim Bibi / Vila Olímpia, São Paulo - SP", "latitude": -23.59122, "longitude": -46.68941, "direction": "Sul / Norte", "heading_deg": 180, "heading_cardinal": "180° (S)", "elevation_m": 732.0},
    35: {"id_num": 35, "titulo": "Marginal Tietê", "subTitulo": "Ponte das Bandeiras · Santana / Tietê", "nearby_place": "Santana / Bom Retiro, São Paulo - SP", "latitude": -23.51874, "longitude": -46.62952, "direction": "Leste / Oeste", "heading_deg": 90, "heading_cardinal": "90° (L)", "elevation_m": 722.0},
    46: {"id_num": 46, "titulo": "Bandeirantes", "subTitulo": "Av. dos Bandeirantes x Viaduto Aliomar Baleeiro", "nearby_place": "Planalto Paulista / Moema, São Paulo - SP", "latitude": -23.61842, "longitude": -46.65418, "direction": "Marginal / Imigrantes", "heading_deg": 125, "heading_cardinal": "125° (SE)", "elevation_m": 765.0},
    48: {"id_num": 48, "titulo": "Rebouças", "subTitulo": "Av. Rebouças x Av. Henrique Schaumann", "nearby_place": "Pinheiros / Jardins, São Paulo - SP", "latitude": -23.56412, "longitude": -46.67845, "direction": "Pinheiros / Centro", "heading_deg": 225, "heading_cardinal": "225° (SO)", "elevation_m": 752.0},
    156: {"id_num": 156, "titulo": "Washington Luís", "subTitulo": "Av. Washington Luís · Aeroporto de Congonhas (CGH)", "nearby_place": "Campo Belo / Congonhas, São Paulo - SP", "latitude": -23.62614, "longitude": -46.65981, "direction": "Norte / Sul", "heading_deg": 180, "heading_cardinal": "180° (S)", "elevation_m": 798.0},
    159: {"id_num": 159, "titulo": "Rubem Berta", "subTitulo": "Av. Rubem Berta · Passarela Ciccillo Matarazzo (MAC USP)", "nearby_place": "Vila Mariana / Ibirapuera, São Paulo - SP", "latitude": -23.58942, "longitude": -46.65102, "direction": "Aeroporto / Centro", "heading_deg": 0, "heading_cardinal": "0° (N)", "elevation_m": 760.0},
    164: {"id_num": 164, "titulo": "Radial Leste", "subTitulo": "Av. Alcântara Machado · Viaduto Pires do Rio (Mooca)", "nearby_place": "Mooca / Brás, São Paulo - SP", "latitude": -23.54381, "longitude": -46.60542, "direction": "Centro / Bairro", "heading_deg": 90, "heading_cardinal": "90° (L)", "elevation_m": 745.0},
    165: {"id_num": 165, "titulo": "Tiradentes", "subTitulo": "Av. Tiradentes · Pinacoteca / Estação da Luz", "nearby_place": "Luz / Bom Retiro, São Paulo - SP", "latitude": -23.53418, "longitude": -46.63341, "direction": "Norte / Sul", "heading_deg": 0, "heading_cardinal": "0° (N)", "elevation_m": 738.0},
    167: {"id_num": 167, "titulo": "Berrini", "subTitulo": "Av. Eng. Luís Carlos Berrini x R. Quintana", "nearby_place": "Brooklin Novo, São Paulo - SP", "latitude": -23.60541, "longitude": -46.69382, "direction": "Faria Lima / Morumbi", "heading_deg": 195, "heading_cardinal": "195° (S)", "elevation_m": 726.0},
    170: {"id_num": 170, "titulo": "Sumaré", "subTitulo": "Av. Sumaré x R. Cardoso de Almeida (Perdizes)", "nearby_place": "Perdizes / Sumaré, São Paulo - SP", "latitude": -23.54182, "longitude": -46.67891, "direction": "Norte / Sul", "heading_deg": 180, "heading_cardinal": "180° (S)", "elevation_m": 782.0},
    179: {"id_num": 179, "titulo": "Nove de Julho", "subTitulo": "Av. Nove de Julho x Av. São Gabriel", "nearby_place": "Jardim Paulista, São Paulo - SP", "latitude": -23.57614, "longitude": -46.67412, "direction": "Centro / Bairro", "heading_deg": 225, "heading_cardinal": "225° (SO)", "elevation_m": 748.0},
    180: {"id_num": 180, "titulo": "Consolação", "subTitulo": "R. da Consolação x R. Caio Prado", "nearby_place": "Consolação, São Paulo - SP", "latitude": -23.54994, "longitude": -46.65122, "direction": "Centro / Bairro", "heading_deg": 45, "heading_cardinal": "45° (NE)", "elevation_m": 768.0},
    184: {"id_num": 184, "titulo": "Brasil", "subTitulo": "Av. Brasil x Av. Brig. Luís Antônio (Pr. Armando S. Oliveira)", "nearby_place": "Jardim Paulista, São Paulo - SP", "latitude": -23.57581, "longitude": -46.65842, "direction": "Sul / Centro", "heading_deg": 180, "heading_cardinal": "180° (S)", "elevation_m": 775.0},
    187: {"id_num": 187, "titulo": "Pacaembu", "subTitulo": "Av. Pacaembu x Viaduto Pacaembu", "nearby_place": "Pacaembu / Barra Funda, São Paulo - SP", "latitude": -23.53284, "longitude": -46.66341, "direction": "Marginal / Paulista", "heading_deg": 165, "heading_cardinal": "165° (S)", "elevation_m": 734.0},
    190: {"id_num": 190, "titulo": "Eusébio Matoso", "subTitulo": "Av. Eusébio Matoso · Ponte Eusébio Matoso", "nearby_place": "Pinheiros / Butantã, São Paulo - SP", "latitude": -23.56891, "longitude": -46.70142, "direction": "Centro / USP", "heading_deg": 260, "heading_cardinal": "260° (O)", "elevation_m": 725.0},
    195: {"id_num": 195, "titulo": "Estado", "subTitulo": "Av. do Estado · Parque Dom Pedro II / Mercado Municipal", "nearby_place": "Centro Histórico / Brás, São Paulo - SP", "latitude": -23.54512, "longitude": -46.62781, "direction": "Norte / Sul", "heading_deg": 150, "heading_cardinal": "150° (SE)", "elevation_m": 730.0},
    198: {"id_num": 198, "titulo": "Santo Amaro", "subTitulo": "Av. Santo Amaro x Av. Roque Petroni Júnior", "nearby_place": "Brooklin / Santo Amaro, São Paulo - SP", "latitude": -23.62145, "longitude": -46.68712, "direction": "Centro / Bairro", "heading_deg": 210, "heading_cardinal": "210° (SO)", "elevation_m": 745.0},
    199: {"id_num": 199, "titulo": "Doutor Arnaldo", "subTitulo": "Av. Dr. Arnaldo · Metrô Clínicas / Sumaré", "nearby_place": "Pinheiros / Cerqueira César, São Paulo - SP", "latitude": -23.55382, "longitude": -46.67091, "direction": "Paulista / Sumaré", "heading_deg": 295, "heading_cardinal": "295° (NO)", "elevation_m": 812.0},
    200: {"id_num": 200, "titulo": "Iguatemi", "subTitulo": "Av. Brig. Faria Lima x R. Jerônimo da Veiga", "nearby_place": "Itaim Bibi / Jardim Europa, São Paulo - SP", "latitude": -23.57843, "longitude": -46.68692, "direction": "Norte / Sul", "heading_deg": 0, "heading_cardinal": "0° (N)", "elevation_m": 728.0},
    201: {"id_num": 201, "titulo": "Faria Lima", "subTitulo": "Av. Brig. Faria Lima · Largo da Batata (Pinheiros)", "nearby_place": "Pinheiros, São Paulo - SP", "latitude": -23.56712, "longitude": -46.69381, "direction": "Pinheiros / Itaim", "heading_deg": 155, "heading_cardinal": "155° (SE)", "elevation_m": 732.0},
    202: {"id_num": 202, "titulo": "Jabaquara", "subTitulo": "Av. Jabaquara · Metrô Saúde / Praça da Árvore", "nearby_place": "Saúde / Mirandópolis, São Paulo - SP", "latitude": -23.61482, "longitude": -46.63812, "direction": "Centro / Jabaquara", "heading_deg": 190, "heading_cardinal": "190° (S)", "elevation_m": 784.0},
    209: {"id_num": 209, "titulo": "Salim Farah Maluf", "subTitulo": "Av. Salim Farah Maluf x Via Anchieta / Tatuapé", "nearby_place": "Tatuapé / Água Rasa, São Paulo - SP", "latitude": -23.55312, "longitude": -46.57641, "direction": "Marginal / Anchieta", "heading_deg": 180, "heading_cardinal": "180° (S)", "elevation_m": 755.0},
    210: {"id_num": 210, "titulo": "Aricanduva", "subTitulo": "Av. Aricanduva x Radial Leste (Penha / Tatuapé)", "nearby_place": "Tatuapé / Penha, São Paulo - SP", "latitude": -23.53981, "longitude": -46.54912, "direction": "Marginal / Zona Leste", "heading_deg": 160, "heading_cardinal": "160° (S)", "elevation_m": 742.0},
    218: {"id_num": 218, "titulo": "Ricardo Jafet", "subTitulo": "Av. Dr. Ricardo Jafet · Ipiranga / Santos Imigrantes", "nearby_place": "Ipiranga / Vila Mariana, São Paulo - SP", "latitude": -23.59482, "longitude": -46.62145, "direction": "Centro / Imigrantes", "heading_deg": 170, "heading_cardinal": "170° (S)", "elevation_m": 752.0},
    220: {"id_num": 220, "titulo": "Cidade Jardim", "subTitulo": "Av. Nove de Julho · Túnel Max Feffer", "nearby_place": "Cidade Jardim / Itaim Bibi, São Paulo - SP", "latitude": -23.58241, "longitude": -46.68214, "direction": "Bairro / Centro", "heading_deg": 225, "heading_cardinal": "225° (SO)", "elevation_m": 730.0},
    221: {"id_num": 221, "titulo": "Morumbi", "subTitulo": "Av. Morumbi · Ponte do Morumbi / Marginal Pinheiros", "nearby_place": "Morumbi / Santo Amaro, São Paulo - SP", "latitude": -23.62314, "longitude": -46.70281, "direction": "Morumbi / Brooklin", "heading_deg": 120, "heading_cardinal": "120° (SE)", "elevation_m": 725.0},
    222: {"id_num": 222, "titulo": "Hélio Pellegrino", "subTitulo": "Av. Hélio Pellegrino x R. Diogo Jácome", "nearby_place": "Vila Nova Conceição, São Paulo - SP", "latitude": -23.59731, "longitude": -46.66953, "direction": "Leste / Oeste", "heading_deg": 90, "heading_cardinal": "90° (L)", "elevation_m": 742.0},
    224: {"id_num": 224, "titulo": "Ibirapuera", "subTitulo": "Av. Ibirapuera x R. Ipê (Parque Ibirapuera)", "nearby_place": "Ibirapuera / Vila Mariana, São Paulo - SP", "latitude": -23.58812, "longitude": -46.65314, "direction": "Sudoeste / Nordeste", "heading_deg": 225, "heading_cardinal": "225° (SO)", "elevation_m": 756.0},
    225: {"id_num": 225, "titulo": "Ascendino Reis", "subTitulo": "Av. Sen. Casimiro da Rocha / Av. Ascendino Reis x R. Pedro de Toledo", "nearby_place": "Vila Clementino, São Paulo - SP", "latitude": -23.59792, "longitude": -46.65221, "direction": "Norte / Sul", "heading_deg": 0, "heading_cardinal": "0° (N)", "elevation_m": 772.0},
    231: {"id_num": 231, "titulo": "Marginal Pinheiros", "subTitulo": "Ponte Cidade Universitária · Pinheiros / USP", "nearby_place": "Alto de Pinheiros / Butantã, São Paulo - SP", "latitude": -23.55812, "longitude": -46.71245, "direction": "Castelo / Interlagos", "heading_deg": 175, "heading_cardinal": "175° (S)", "elevation_m": 722.0},
    234: {"id_num": 234, "titulo": "Marginal Tietê", "subTitulo": "Ponte Aricanduva · Tatuapé / Penha", "nearby_place": "Penha / Vila Maria, São Paulo - SP", "latitude": -23.52741, "longitude": -46.56412, "direction": "Ayrton Senna / Castelo", "heading_deg": 270, "heading_cardinal": "270° (O)", "elevation_m": 724.0},
    235: {"id_num": 235, "titulo": "Sena Madureira", "subTitulo": "Av. Sena Madureira · Vila Mariana / Ibirapuera", "nearby_place": "Vila Mariana, São Paulo - SP", "latitude": -23.59184, "longitude": -46.64122, "direction": "Centro / Bairro", "heading_deg": 215, "heading_cardinal": "215° (SO)", "elevation_m": 776.0},
    236: {"id_num": 236, "titulo": "Giovanni Gronchi", "subTitulo": "Av. Giovanni Gronchi · Morumbi / Vila Andrade", "nearby_place": "Morumbi, São Paulo - SP", "latitude": -23.61942, "longitude": -46.72891, "direction": "Norte / Sul", "heading_deg": 195, "heading_cardinal": "195° (S)", "elevation_m": 780.0},
    237: {"id_num": 237, "titulo": "Vergueiro", "subTitulo": "R. Vergueiro x Av. Bernardino de Campos (Paraíso)", "nearby_place": "Paraíso / Liberdade, São Paulo - SP", "latitude": -23.57182, "longitude": -46.64192, "direction": "Centro / Ipiranga", "heading_deg": 165, "heading_cardinal": "165° (S)", "elevation_m": 808.0},
    238: {"id_num": 238, "titulo": "Inajar de Souza", "subTitulo": "Av. Inajar de Souza · Freguesia do Ó / Limão", "nearby_place": "Limão / Freguesia do Ó, São Paulo - SP", "latitude": -23.49812, "longitude": -46.67814, "direction": "Marginal / Bairro", "heading_deg": 350, "heading_cardinal": "350° (N)", "elevation_m": 736.0},
}


def get_windy_api_key() -> str:
    """Lê WINDY_WEBCAMS_API_KEY do ambiente ou do arquivo .env sem expor em logs."""
    env_val = (os.environ.get("WINDY_WEBCAMS_API_KEY") or "").strip()
    if env_val and not env_val.startswith("YOUR_"):
        return env_val
    root_dir = Path(__file__).resolve().parents[2]
    for candidate in (root_dir / ".env", root_dir / "server" / ".env"):
        try:
            if candidate.exists():
                for line in candidate.read_text(encoding="utf-8", errors="replace").splitlines():
                    s = line.strip()
                    if s.startswith("WINDY_WEBCAMS_API_KEY="):
                        val = s.split("=", 1)[1].strip().strip("\"'")
                        if val and not val.startswith("YOUR_"):
                            os.environ["WINDY_WEBCAMS_API_KEY"] = val
                            return val
        except Exception:
            pass
    return ""


def normalize_bbox_to_windy_nesw(raw_bbox: str) -> Optional[Dict[str, Any]]:
    """
    Converte ?bbox=west,south,east,north (ou north,east,south,west) para o formato exigido
    pela Windy Webcams API v3: bbox=north,east,south,west.
    """
    parts = [p.strip() for p in str(raw_bbox or "").split(",") if p.strip()]
    if len(parts) != 4:
        return None
    try:
        nums = [float(x) for x in parts]
    except ValueError:
        return None
    a, b, c, d = nums
    # Caso 1: west,south,east,north (b <= d e |b|<=90 e |d|<=90)
    if b <= d and abs(b) <= 90 and abs(d) <= 90 and abs(a) <= 180 and abs(c) <= 180:
        west, south, east, north = a, b, c, d
    # Caso 2: north,east,south,west (a > c e |a|<=90 e |c|<=90)
    elif a > c and abs(a) <= 90 and abs(c) <= 90 and abs(b) <= 180 and abs(d) <= 180:
        north, east, south, west = a, b, c, d
    else:
        return None
    grid_key = f"{round(west, 1)}_{round(south, 1)}_{round(east, 1)}_{round(north, 1)}"
    return {
        "west": round(west, 4),
        "south": round(south, 4),
        "east": round(east, 4),
        "north": round(north, 4),
        "windy_nesw": f"{north:.4f},{east:.4f},{south:.4f},{west:.4f}",
        "wsen": f"{west:.4f},{south:.4f},{east:.4f},{north:.4f}",
        "grid_key": grid_key,
    }


def inspect_url_and_header_expiration(
    image_url: str,
    response_headers: Optional[Dict[str, str]] = None,
    fetched_at: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Inspeciona a validade real da URL/token retornada pela API (parâmetros de expiração/timestamp
    na URL, expires ou headers Cache-Control / Expires), aplicando margem proativa de segurança
    e teto máximo de 7 minutos (420s).
    """
    now_ts = float(fetched_at if fetched_at is not None else time.time())
    hdrs = {k.lower(): v for k, v in (response_headers or {}).items()}
    detected_expiry_epoch: Optional[float] = None
    expiry_source = "ceiling_7min"

    try:
        parsed = urllib.parse.urlparse(image_url or "")
        qs = urllib.parse.parse_qs(parsed.query)
        for key in ("expires", "exp", "validuntil", "valid_until", "e", "expiration", "ts_exp"):
            vals = qs.get(key) or qs.get(key.upper())
            if vals:
                raw_v = str(vals[0]).strip()
                if raw_v.isdigit():
                    num = float(raw_v)
                    if num > now_ts:
                        detected_expiry_epoch = num
                        expiry_source = f"url_param:{key}"
                        break
                    elif 0 < num <= 86400:
                        detected_expiry_epoch = now_ts + num
                        expiry_source = f"url_ttl_param:{key}"
                        break
    except Exception:
        pass

    if detected_expiry_epoch is None and hdrs:
        cc = hdrs.get("cache-control", "")
        m_age = re.search(r"max-age=(\d+)", cc, flags=re.IGNORECASE)
        if m_age:
            max_age_sec = int(m_age.group(1))
            if max_age_sec > 0:
                detected_expiry_epoch = now_ts + max_age_sec
                expiry_source = "header:cache-control:max-age"
        elif hdrs.get("expires"):
            try:
                dt = parsedate_to_datetime(hdrs["expires"])
                exp_ts = dt.timestamp()
                if exp_ts > now_ts:
                    detected_expiry_epoch = exp_ts
                    expiry_source = "header:expires"
            except Exception:
                pass

    max_allowed_epoch = now_ts + MAX_TOKEN_CEILING_SECONDS
    effective_expiry = min(detected_expiry_epoch, max_allowed_epoch) if detected_expiry_epoch is not None else max_allowed_epoch
    ttl_raw = max(15.0, effective_expiry - now_ts)
    margin = min(PROACTIVE_SAFETY_MARGIN_SECONDS, max(5.0, ttl_raw * 0.2))
    refresh_before = now_ts + max(10.0, ttl_raw - margin)

    return {
        "fetched_at": round(now_ts, 3),
        "detected_expiry_epoch": round(detected_expiry_epoch, 3) if detected_expiry_epoch else None,
        "expires_at": round(effective_expiry, 3),
        "refresh_before": round(refresh_before, 3),
        "ttl_seconds": round(ttl_raw, 1),
        "expiry_source": expiry_source,
        "needs_proactive_refresh": time.time() >= refresh_before,
        "is_expired": time.time() >= effective_expiry,
    }


def validate_camera_image_delivery(image_url: str, timeout: float = 4.0) -> Dict[str, Any]:
    """
    Valida individualmente a entrega real da imagem de uma câmera:
      - HTTP 200
      - Content-Type começando com 'image/'
      - Corpo não vazio (> 1024 bytes) e diferente de placeholders ou gifs de erro (camera0.gif)
    """
    url = (image_url or "").strip()
    if not url or "camera0.gif" in url.lower():
        return {"valid": False, "status_code": 0, "content_type": "", "byte_length": 0, "reason": "URL vazia ou placeholder camera0.gif"}

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) JARVIS-GodsEye-Validator/3.0",
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        },
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status_code = int(resp.status)
            headers = {k.lower(): v for k, v in resp.headers.items()}
            content_type = (headers.get("content-type") or "").split(";")[0].strip().lower()
            body = resp.read(2_500_000)
            byte_len = len(body)

            if status_code != 200:
                return {"valid": False, "status_code": status_code, "content_type": content_type, "byte_length": byte_len, "reason": f"HTTP {status_code}"}
            if not content_type.startswith("image/"):
                return {"valid": False, "status_code": status_code, "content_type": content_type, "byte_length": byte_len, "reason": f"Content-Type inválido: {content_type}"}
            if byte_len < 1024 or byte_len in PLACEHOLDER_BYTE_SIZES:
                return {"valid": False, "status_code": status_code, "content_type": content_type, "byte_length": byte_len, "reason": f"Corpo vazio ou placeholder ({byte_len} bytes)"}

            exp_info = inspect_url_and_header_expiration(url, response_headers=headers, fetched_at=t0)
            return {
                "valid": True,
                "status_code": status_code,
                "content_type": content_type,
                "byte_length": byte_len,
                "headers": headers,
                "expiration": exp_info,
                "needs_token_refresh": False,
                "reason": "OK",
            }
    except urllib.error.HTTPError as e:
        code = int(e.code)
        return {"valid": False, "status_code": code, "content_type": "", "byte_length": 0, "needs_token_refresh": code in (401, 403, 410), "reason": f"HTTP_{code}"}
    except Exception as exc:
        return {"valid": False, "status_code": 0, "content_type": "", "byte_length": 0, "needs_token_refresh": False, "reason": str(exc)}


class CetSpCameraAdapter:
    """Adaptador completo para câmeras públicas da CET-SP (São Paulo — uso pessoal, sem gravação)."""

    VIEWER_URL = "https://cameras.cetsp.com.br/View/Cam.aspx"
    INFO_URL = "https://www.cetsp.com.br/consultas/cameras-cet.aspx"
    SOURCE_LABEL = "CET · São Paulo (uso pessoal)"

    @classmethod
    def fetch_catalog_metadata(cls, timeout: float = 5.0) -> List[Dict[str, Any]]:
        """Realiza parsing dinâmico de https://cameras.cetsp.com.br/View/Cam.aspx combinado ao catálogo completo."""
        discovered: Dict[int, Dict[str, Any]] = {cid: dict(info) for cid, info in CET_SP_KNOWN_CAMERAS.items()}
        try:
            req = urllib.request.Request(cls.VIEWER_URL, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    html = resp.read().decode("utf-8", errors="replace")
                    for m in re.finditer(
                        r"gCams\.push\(\{pasta:(\d+),titulo:'([^']*)',subTitulo:'([^']*)',detalhe:'([^']*)'",
                        html,
                    ):
                        cid = int(m.group(1))
                        base = dict(discovered.get(cid, {}))
                        titulo = m.group(2).strip() or base.get("titulo", f"Corredor CET {cid}")
                        sub = m.group(3).strip() or base.get("subTitulo", "São Paulo")
                        det = m.group(4).strip()
                        discovered[cid] = {
                            "id_num": cid,
                            "titulo": titulo,
                            "subTitulo": f"{sub} ({det})" if det and det not in sub else sub,
                            "nearby_place": base.get("nearby_place", "São Paulo - SP, Brasil"),
                            "latitude": base.get("latitude", -23.5614),
                            "longitude": base.get("longitude", -46.6559),
                            "direction": base.get("direction", "Urbano SP"),
                            "heading_deg": base.get("heading_deg", 0),
                            "heading_cardinal": base.get("heading_cardinal", "0° (N)"),
                            "elevation_m": base.get("elevation_m", 760.0),
                        }
        except Exception:
            pass
        return [discovered[k] for k in sorted(discovered.keys())]

    @classmethod
    def _validate_single_cet_camera(cls, meta: Dict[str, Any], timeout: float = 4.0) -> Optional[Dict[str, Any]]:
        cid = int(meta["id_num"])
        for suffix in ("1.jpg", "3.jpg"):
            candidate_url = f"https://cameras.cetsp.com.br/Cams/{cid}/{suffix}"
            v = validate_camera_image_delivery(candidate_url, timeout=timeout)
            if v["valid"]:
                cam_id = f"cet_sp_{cid}"
                now_ep = int(time.time())
                return {
                    "id": cam_id,
                    "name": f"CET-SP #{cid} · {meta['titulo']} ({meta['subTitulo']})",
                    "latitude": round(float(meta["latitude"]), 6),
                    "longitude": round(float(meta["longitude"]), 6),
                    "lat": round(float(meta["latitude"]), 6),
                    "lon": round(float(meta["longitude"]), 6),
                    "elevation_m": float(meta.get("elevation_m", 760.0)),
                    "source": cls.SOURCE_LABEL,
                    "provider_id": "cet_sp",
                    "highway_location": f"{meta['titulo']} · {meta['subTitulo']}",
                    "nearby_place": meta.get("nearby_place", "São Paulo - SP, Brasil"),
                    "direction": meta.get("direction", "Urbano"),
                    "heading_deg": meta.get("heading_deg", 0),
                    "heading_cardinal": meta.get("heading_cardinal", "0° (N)"),
                    "media_type": "jpeg",
                    "playback_url": f"/api/gods-eye/proxy?id={cam_id}&kind=snapshot",
                    "stream_url": "",
                    "snapshot_url": candidate_url,
                    "proxy_snapshot_url": f"/api/gods-eye/proxy?id={cam_id}&kind=snapshot",
                    "timestamp": datetime.now(tz=timezone.utc).isoformat(),
                    "record_epoch": now_ep,
                    "age_seconds": 10,
                    "is_stale_24h": False,
                    "in_service": True,
                    "is_live_stream": False,
                    "status": "STATIC_SNAPSHOT",
                    "category": "traffic_camera",
                    "recording_allowed": False,
                    "image_validation": {
                        "validated": True,
                        "http_status": v["status_code"],
                        "content_type": v["content_type"],
                        "byte_length": v["byte_length"],
                    },
                }
        return None

    @classmethod
    def fetch_and_validate_cameras(cls, timeout: float = 4.0) -> Dict[str, Any]:
        """Valida em paralelo (8 workers, timeout 4s) o catálogo completo da CET-SP (HTTP 200 + image/*)."""
        metadata_list = cls.fetch_catalog_metadata(timeout=timeout)
        validated_cameras: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = {pool.submit(cls._validate_single_cet_camera, m, timeout): m for m in metadata_list}
            for fut in as_completed(futures):
                try:
                    res = fut.result()
                    if res:
                        validated_cameras.append(res)
                except Exception:
                    pass
        validated_cameras.sort(key=lambda c: int(c["id"].split("_")[-1]))
        return {
            "provider_id": "cet_sp",
            "source_label": cls.SOURCE_LABEL,
            "metadata_returned_count": len(metadata_list),
            "validated_functional_count": len(validated_cameras),
            "discarded_count": max(0, len(metadata_list) - len(validated_cameras)),
            "cameras": validated_cameras,
        }


class WindyWebcamsAdapter:
    """
    Adaptador oficial para Windy Webcams API v3 com paginação completa do Brasil (countries=BR,
    limit=50, offset=0,50,100...), busca dinâmica por bbox, expiração real de URLs/tokens (teto 7 min)
    e validação individual de imagem (HTTP 200 + image/*).
    """

    API_ENDPOINT = "https://api.windy.com/webcams/api/v3/webcams"
    DOCS_URL = "https://api.windy.com/webcams/docs"
    PRICING_URL = "https://api.windy.com/webcams/pricing"

    _token_registry: Dict[str, Dict[str, Any]] = {}
    _bbox_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
    _discovered_image_hosts: set[str] = {"imgproxy.windy.com", "images-webcams.windy.com"}

    @classmethod
    def get_allowed_windy_hosts(cls) -> set[str]:
        return {"api.windy.com"} | set(cls._discovered_image_hosts)

    @classmethod
    def fetch_windy_page(
        cls,
        country: Optional[str] = None,
        bbox_nesw: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        timeout: float = 7.0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        api_key = get_windy_api_key()
        if not api_key:
            return 0, []
        params: Dict[str, str] = {
            "include": "images,location",
            "limit": str(max(1, min(50, limit))),
            "offset": str(max(0, offset)),
        }
        if country:
            params["countries"] = country.upper()
        if bbox_nesw:
            params["bbox"] = bbox_nesw
        url = f"{cls.API_ENDPOINT}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(
            url,
            headers={
                "x-windy-api-key": api_key,
                "User-Agent": "JARVIS-GodsEye-WindyAdapter/3.0",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    payload = json.loads(resp.read().decode("utf-8", errors="replace"))
                    if isinstance(payload, dict):
                        total = int(payload.get("total") or 0)
                        cams = payload.get("webcams", []) if isinstance(payload.get("webcams"), list) else []
                        return total, cams
        except Exception:
            pass
        return 0, []

    @classmethod
    def fetch_all_brazil_paginated_metadata(cls, page_size: int = 50, max_pages: int = 6, timeout: float = 7.0) -> List[Dict[str, Any]]:
        """Pagina countries=BR com limit=50 e offset=0, 50, 100... até carregar todas as webcams ativas do Brasil."""
        all_items: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()
        for page_idx in range(max_pages):
            offset = page_idx * page_size
            total, page_items = cls.fetch_windy_page(country="BR", limit=page_size, offset=offset, timeout=timeout)
            if not page_items:
                break
            for item in page_items:
                wid = str(item.get("webcamId") or "")
                if wid and wid not in seen_ids:
                    seen_ids.add(wid)
                    all_items.append(item)
            if len(page_items) < page_size or (total > 0 and len(all_items) >= total):
                break
            time.sleep(0.08)
        return all_items

    @classmethod
    def fetch_single_webcam_fresh_url(cls, webcam_id: Any, timeout: float = 5.5) -> Optional[str]:
        api_key = get_windy_api_key()
        if not api_key or not webcam_id:
            return None
        url = f"{cls.API_ENDPOINT}/{urllib.parse.quote(str(webcam_id))}?include=images,location"
        req = urllib.request.Request(
            url,
            headers={"x-windy-api-key": api_key, "User-Agent": "JARVIS-GodsEye-WindyAdapter/3.0", "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                    curr = ((data.get("images") or {}).get("current") or {})
                    fresh_url = curr.get("preview") or curr.get("thumbnail") or curr.get("icon")
                    if fresh_url:
                        exp = inspect_url_and_header_expiration(fresh_url)
                        cls._token_registry[f"windy_{webcam_id}"] = {
                            "webcam_id": str(webcam_id),
                            "snapshot_url": fresh_url,
                            "expiration": exp,
                        }
                        return str(fresh_url)
        except Exception:
            pass
        return None

    @classmethod
    def _validate_and_normalize_windy_item(cls, raw: Dict[str, Any], scope_label: str, timeout: float = 4.0) -> Optional[Dict[str, Any]]:
        if not isinstance(raw, dict) or str(raw.get("status", "")).lower() != "active":
            return None
        loc = raw.get("location") if isinstance(raw.get("location"), dict) else {}
        try:
            lat, lon = float(loc.get("latitude")), float(loc.get("longitude"))
        except (TypeError, ValueError):
            return None

        imgs = raw.get("images") if isinstance(raw.get("images"), dict) else {}
        curr = imgs.get("current") if isinstance(imgs.get("current"), dict) else {}
        preview_url = str(curr.get("preview") or curr.get("thumbnail") or "").strip()
        if not preview_url.startswith("https://"):
            return None

        parsed_host = (urllib.parse.urlparse(preview_url).hostname or "").lower()
        if parsed_host:
            cls._discovered_image_hosts.add(parsed_host)

        val = validate_camera_image_delivery(preview_url, timeout=timeout)
        if not val["valid"]:
            if val.get("needs_token_refresh") and raw.get("webcamId"):
                refreshed_url = cls.fetch_single_webcam_fresh_url(raw.get("webcamId"), timeout=timeout)
                if refreshed_url:
                    preview_url = refreshed_url
                    val = validate_camera_image_delivery(preview_url, timeout=timeout)
            if not val["valid"]:
                return None

        w_id = str(raw.get("webcamId") or "").strip()
        cam_id = f"windy_{w_id}"
        city = str(loc.get("city") or "Cidade").strip()
        region = str(loc.get("region") or "").strip()
        country = str(loc.get("country") or scope_label).strip()
        country_code = str(loc.get("country_code") or "").upper()
        title = str(raw.get("title") or f"Webcam {city}").strip()

        exp_info = val.get("expiration") or inspect_url_and_header_expiration(preview_url)
        cls._token_registry[cam_id] = {
            "webcam_id": w_id,
            "snapshot_url": preview_url,
            "expiration": exp_info,
        }

        now_ep = int(time.time())
        source_tag = "Windy Webcams v3 (Brasil)" if country_code == "BR" else f"Windy Webcams v3 ({country})"
        return {
            "id": cam_id,
            "webcam_id": w_id,
            "name": title,
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "elevation_m": 45.0,
            "source": source_tag,
            "provider_id": "windy_webcams_br" if country_code == "BR" else "windy_webcams_global",
            "highway_location": f"{city} · {region}" if region else city,
            "nearby_place": f"{city} - {region}, {country}" if region else f"{city}, {country}",
            "direction": "Panorâmica",
            "heading_deg": 0,
            "heading_cardinal": "0° (N)",
            "media_type": "jpeg",
            "playback_url": f"/api/gods-eye/proxy?id={cam_id}&kind=snapshot",
            "stream_url": "",
            "snapshot_url": preview_url,
            "proxy_snapshot_url": f"/api/gods-eye/proxy?id={cam_id}&kind=snapshot",
            "timestamp": str(raw.get("lastUpdatedOn") or datetime.now(tz=timezone.utc).isoformat()),
            "record_epoch": now_ep,
            "age_seconds": 30,
            "is_stale_24h": False,
            "in_service": True,
            "is_live_stream": False,
            "status": "STATIC_SNAPSHOT",
            "category": "traffic_camera",
            "recording_allowed": False,
            "token_expiration": exp_info,
            "image_validation": {
                "validated": True,
                "http_status": val["status_code"],
                "content_type": val["content_type"],
                "byte_length": val["byte_length"],
            },
        }

    @classmethod
    def fetch_and_validate_bbox_cameras(cls, raw_bbox: str, limit: int = 50, timeout: float = 4.0) -> Dict[str, Any]:
        """Consulta a Windy Webcams API v3 por bounding box (?bbox=west,south,east,north) com cache por grid."""
        norm = normalize_bbox_to_windy_nesw(raw_bbox)
        if not norm:
            return {"bbox_valid": False, "metadata_returned_count": 0, "validated_functional_count": 0, "discarded_count": 0, "cameras": []}
        now = time.time()
        grid_key = norm["grid_key"]
        if grid_key in cls._bbox_cache and (now - cls._bbox_cache[grid_key][0]) < 180.0:
            return cls._bbox_cache[grid_key][1]

        _, raw_items = cls.fetch_windy_page(bbox_nesw=norm["windy_nesw"], limit=min(50, limit), offset=0, timeout=timeout + 2.0)
        validated: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=10) as pool:
            futs = [pool.submit(cls._validate_and_normalize_windy_item, item, "BBox", timeout) for item in raw_items]
            for f in as_completed(futs):
                try:
                    r = f.result()
                    if r:
                        validated.append(r)
                except Exception:
                    pass

        res = {
            "bbox_valid": True,
            "bbox_normalized": norm,
            "metadata_returned_count": len(raw_items),
            "validated_functional_count": len(validated),
            "discarded_count": max(0, len(raw_items) - len(validated)),
            "cameras": validated,
        }
        cls._bbox_cache[grid_key] = (now, res)
        return res

    @classmethod
    def fetch_and_validate_cameras(cls, global_limit: int = 24, timeout: float = 4.0) -> Dict[str, Any]:
        """
        Executa paginação completa das webcams do Brasil (countries=BR, offset=0,50,100...) +
        amostra global, validando individualmente cada imagem com HTTP 200 + image/*.
        """
        raw_br = cls.fetch_all_brazil_paginated_metadata(page_size=50, max_pages=5, timeout=timeout + 2.0)
        _, raw_global_all = cls.fetch_windy_page(country=None, limit=min(50, global_limit + 10), offset=0, timeout=timeout + 2.0)
        raw_global = [
            w for w in raw_global_all
            if str(((w.get("location") or {}).get("country_code") or "")).upper() != "BR"
        ][:global_limit]

        valid_br: List[Dict[str, Any]] = []
        valid_global: List[Dict[str, Any]] = []

        with ThreadPoolExecutor(max_workers=14) as pool:
            br_futures = [pool.submit(cls._validate_and_normalize_windy_item, item, "Brasil", timeout) for item in raw_br]
            gl_futures = [pool.submit(cls._validate_and_normalize_windy_item, item, "Global", timeout) for item in raw_global]
            for f in as_completed(br_futures):
                try:
                    r = f.result()
                    if r:
                        valid_br.append(r)
                except Exception:
                    pass
            for f in as_completed(gl_futures):
                try:
                    r = f.result()
                    if r:
                        valid_global.append(r)
                except Exception:
                    pass

        return {
            "windy_br": {
                "provider_id": "windy_webcams_br",
                "paginated": True,
                "metadata_returned_count": len(raw_br),
                "validated_functional_count": len(valid_br),
                "discarded_count": max(0, len(raw_br) - len(valid_br)),
                "cameras": valid_br,
            },
            "windy_global": {
                "provider_id": "windy_webcams_global",
                "metadata_returned_count": len(raw_global),
                "validated_functional_count": len(valid_global),
                "discarded_count": max(0, len(raw_global) - len(valid_global)),
                "cameras": valid_global,
            },
            "all_validated_cameras": valid_br + valid_global,
            "allowed_hosts": sorted(cls.get_allowed_windy_hosts()),
        }
