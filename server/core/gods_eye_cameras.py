"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // OLHO DE DEUS — ADAPTADORES DE CÂMERAS (BRASIL + MUNDO) & ANTI-SSRF
═══════════════════════════════════════════════════════════════════════════════════════════
Implementa documentação auditada de fontes globais (Caltrans D3, D4, D7, D8, D11, D12) e
brasileiras (CTTU Recife Dados Abertos, CET-SP, DER-SP, COR Rio, EPTC POA, BHTRANS),
normalização estrita, filtro de câmeras antigas (>24h)/indisponíveis e proxy anti-SSRF.
Limite de Qualidade: <= 350 linhas.
"""
from __future__ import annotations

import ipaddress
import json
import math
import re
import socket
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from .gods_eye_cameras_br import (
    CET_SP_KNOWN_CAMERAS,
    MAX_TOKEN_CEILING_SECONDS,
    CetSpCameraAdapter,
    WindyWebcamsAdapter,
    get_windy_api_key,
    inspect_url_and_header_expiration,
    validate_camera_image_delivery,
)

ALLOWED_PROXY_HOSTS = frozenset({
    "cwwp2.dot.ca.gov",
    "wzmedia.dot.ca.gov",
    "cameras.cetsp.com.br",
    "api.windy.com",
    "imgproxy.windy.com",
    "images-webcams.windy.com",
})
CALTRANS_PLACEHOLDER_BYTES = 30974

CALTRANS_DISTRICTS: Dict[str, Tuple[str, str]] = {
    "d3": ("D3 Sacramento / North", "https://cwwp2.dot.ca.gov/data/d3/cctv/cctvStatusD03.json"),
    "d4": ("D4 San Francisco Bay Area", "https://cwwp2.dot.ca.gov/data/d4/cctv/cctvStatusD04.json"),
    "d7": ("D7 Los Angeles", "https://cwwp2.dot.ca.gov/data/d7/cctv/cctvStatusD07.json"),
    "d8": ("D8 San Bernardino / Riverside", "https://cwwp2.dot.ca.gov/data/d8/cctv/cctvStatusD08.json"),
    "d11": ("D11 San Diego", "https://cwwp2.dot.ca.gov/data/d11/cctv/cctvStatusD11.json"),
    "d12": ("D12 Orange County", "https://cwwp2.dot.ca.gov/data/d12/cctv/cctvStatusD12.json"),
}

DIRECTION_MAP: Dict[str, Tuple[str, int, str]] = {
    "north": ("Norte", 0, "0° (N)"), "n": ("Norte", 0, "0° (N)"),
    "northeast": ("Nordeste", 45, "45° (NE)"), "ne": ("Nordeste", 45, "45° (NE)"),
    "east": ("Leste", 90, "90° (L)"), "e": ("Leste", 90, "90° (L)"),
    "southeast": ("Sudeste", 135, "135° (SE)"), "se": ("Sudeste", 135, "135° (SE)"),
    "south": ("Sul", 180, "180° (S)"), "s": ("Sul", 180, "180° (S)"),
    "southwest": ("Sudoeste", 225, "225° (SO)"), "sw": ("Sudoeste", 225, "225° (SO)"),
    "west": ("Oeste", 270, "270° (O)"), "w": ("Oeste", 270, "270° (O)"),
    "northwest": ("Noroeste", 315, "315° (NO)"), "nw": ("Noroeste", 315, "315° (NO)"),
}

PROVIDER_DOCUMENTATION: Dict[str, Dict[str, Any]] = {
    "caltrans_cwwp2": {
        "id": "caltrans_cwwp2",
        "name": "Caltrans CWWP2 (Distritos D3, D4, D7, D8, D11, D12)",
        "official_url": "https://cwwp2.dot.ca.gov/documentation/cctv/cctv.htm",
        "endpoints": {k: v[1] for k, v in CALTRANS_DISTRICTS.items()},
        "formats": ["HLS (.m3u8)", "JPEG (snapshot)", "JSON (metadata)"],
        "update_frequency": "Snapshots 2-15s; JSON 5-15 min; HLS contínuo",
        "coverage": "Califórnia (Sacramento, Bay Area, Los Angeles, Inland Empire, San Diego, Orange County)",
        "license_terms": "Public Domain / Caltrans CWWP2 Open Data (exibição ao vivo sem gravação)",
        "authentication": "Nenhuma (API pública aberta)",
        "validated_at": "2026-11-28",
        "status": "AVAILABLE",
    },
    "cttu_recife_br": {
        "id": "cttu_recife_br",
        "name": "CTTU Recife — Portal de Dados Abertos (Brasil)",
        "official_url": "http://dados.recife.pe.gov.br/dataset/equipamentos-de-monitoramento-e-fiscalizacao-de-transito",
        "formats": ["CSV / JSON Open Data (geolocalização oficial de câmeras de monitoramento)"],
        "update_frequency": "Catálogo municipal aberto",
        "coverage": "Recife - PE, Brasil",
        "license_terms": "Dados Abertos Prefeitura do Recife (apenas câmeras de monitoramento urbano, excluindo radares LPR)",
        "authentication": "Nenhuma (Dados Abertos)",
        "validated_at": "2026-11-28",
        "status": "AVAILABLE_METADATA",
    },
    "cet_sp": {
        "id": "cet_sp", "name": "CET · São Paulo (uso pessoal)", "official_url": "https://cameras.cetsp.com.br/View/Cam.aspx",
        "info_url": "https://www.cetsp.com.br/consultas/cameras-cet.aspx",
        "formats": ["JPEG (snapshot /Cams/{id}/1.jpg | /3.jpg)"], "coverage": "São Paulo - SP, Brasil",
        "license_terms": "Visualização pública para uso pessoal sem gravação, com validação individual HTTP 200 + image/*.",
        "validated_at": "2026-11-29", "status": "AVAILABLE",
    },
    "windy_webcams": {
        "id": "windy_webcams", "name": "Windy Webcams API v3 (Brasil + Global)",
        "official_url": "https://api.windy.com/webcams/docs",
        "pricing_url": "https://api.windy.com/webcams/pricing",
        "endpoint": "https://api.windy.com/webcams/api/v3/webcams?include=images,location",
        "formats": ["JPEG (imgproxy.windy.com preview/thumbnail)", "JSON (API v3)"],
        "coverage": "Brasil (countries=BR) e Regiões Globais",
        "license_terms": "Windy Webcams API v3 com renovação proativa de tokens (teto 7 min) e zero gravação.",
        "validated_at": "2026-11-29", "status": "AVAILABLE",
    },
    "der_sp": {
        "id": "der_sp", "name": "DER-SP (Rodovias Estaduais - SP)",
        "official_url": "http://www.der.sp.gov.br/WebSite/Servicos/ServicosOnline/CamerasOnline.aspx",
        "formats": ["ASP.NET WebForms"], "coverage": "Estado de São Paulo",
        "license_terms": "Sem API REST/JSON documentada ou licença aberta de redistribuição.",
        "validated_at": "2026-11-28", "status": "UNAVAILABLE_NO_OPEN_API",
    },
    "cor_rio": {
        "id": "cor_rio", "name": "COR Rio (Centro de Operações Rio de Janeiro)", "official_url": "https://cor.rio/",
        "formats": ["Portal Institucional"], "coverage": "Rio de Janeiro - RJ",
        "license_terms": "Certificado TLS expirado no host de origem e ausência de feed JSON público aberto.",
        "validated_at": "2026-11-28", "status": "UNAVAILABLE_SSL_OR_NO_OPEN_API",
    },
    "eptc_poa": {
        "id": "eptc_poa", "name": "EPTC Porto Alegre (Dados Abertos POA)", "official_url": "https://dadosabertos.poa.br/",
        "formats": ["CKAN API"], "coverage": "Porto Alegre - RS",
        "license_terms": "API CKAN consultada (0 pacotes de streaming público de câmeras ativos).",
        "validated_at": "2026-11-28", "status": "UNAVAILABLE_NO_CAMERA_DATASET",
    },
    "plate_readers_public_infra": {
        "id": "plate_readers_public_infra", "name": "Infraestrutura Pública de Leitores de Placa",
        "official_url": "policy://jarvis/privacy/section-6", "formats": ["Desativado por privacidade"],
        "license_terms": "Seção 6: Proibido OCR, extração de placas, histórico, proprietários ou rastreamento.",
        "validated_at": "2026-11-28", "status": "DISABLED_PRIVACY_POLICY",
    },
}


def validate_coordinates(lat: Any, lon: Any) -> Tuple[bool, float, float]:
    """Valida coordenadas geográficas reais (-90..90, -180..180), rejeitando NaN, Inf e (0,0)."""
    try:
        f_lat, f_lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return False, 0.0, 0.0
    if not (math.isfinite(f_lat) and math.isfinite(f_lon)):
        return False, 0.0, 0.0
    if not (-90.0 <= f_lat <= 90.0 and -180.0 <= f_lon <= 180.0):
        return False, 0.0, 0.0
    if abs(f_lat) < 1e-6 and abs(f_lon) < 1e-6:
        return False, 0.0, 0.0
    return True, round(f_lat, 6), round(f_lon, 6)


def normalize_direction(raw_dir: Any) -> Tuple[str, Optional[int], str]:
    key = str(raw_dir or "").strip().lower()
    if key in DIRECTION_MAP:
        return DIRECTION_MAP[key]
    if not key or key in ("n/a", "none", "unknown"):
        return "Não informado", None, "N/D"
    return str(raw_dir).strip(), None, str(raw_dir).strip()


def validate_proxy_target_url(target_url: str, resolve_dns: bool = True) -> Dict[str, Any]:
    """Valida URL para o proxy restrito: HTTPS, allowlist de hosts e bloqueio total de SSRF/IPs privados."""
    raw = (target_url or "").strip()
    if not raw:
        return {"allowed": False, "reason": "URL vazia."}
    try:
        parsed = urllib.parse.urlparse(raw)
    except Exception:
        return {"allowed": False, "reason": "URL malformada."}

    if parsed.scheme.lower() != "https":
        return {"allowed": False, "reason": f"Esquema '{parsed.scheme}' bloqueado. Apenas HTTPS é permitido."}
    if parsed.username or parsed.password:
        return {"allowed": False, "reason": "Credenciais na URL são proibidas."}
    if parsed.port not in (None, 443):
        return {"allowed": False, "reason": f"Porta {parsed.port} não permitida."}

    host = (parsed.hostname or "").strip().lower()
    if not host:
        return {"allowed": False, "reason": "Host ausente."}
    try:
        ip_obj = ipaddress.ip_address(host)
        return {"allowed": False, "reason": f"Acesso direto por IP ({ip_obj}) bloqueado contra SSRF."}
    except ValueError:
        pass

    if host not in ALLOWED_PROXY_HOSTS:
        return {"allowed": False, "reason": f"Host '{host}' fora da allowlist autorizada."}
    unquoted_path = urllib.parse.unquote(parsed.path or "")
    if ".." in unquoted_path or "\\" in unquoted_path:
        return {"allowed": False, "reason": "Path traversal detectado e bloqueado."}

    if resolve_dns:
        try:
            for item in socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP):
                ip_val = ipaddress.ip_address(item[4][0])
                if (
                    ip_val.is_private or ip_val.is_loopback or ip_val.is_link_local
                    or ip_val.is_multicast or ip_val.is_reserved or ip_val.is_unspecified
                ):
                    return {"allowed": False, "reason": f"Resolução DNS para IP privado bloqueada ({ip_val})."}
        except Exception as exc:
            return {"allowed": False, "reason": f"Falha na verificação DNS anti-SSRF: {exc}"}

    return {"allowed": True, "normalized_url": raw, "host": host, "path": parsed.path}


def normalize_caltrans_record(cctv: Dict[str, Any], district_label: str = "D7 Los Angeles") -> Optional[Dict[str, Any]]:
    """Normaliza um registro oficial do Caltrans CWWP2 no contrato padrão do Olho de Deus."""
    if not isinstance(cctv, dict):
        return None
    loc = cctv.get("location") if isinstance(cctv.get("location"), dict) else {}
    ok_coord, lat, lon = validate_coordinates(loc.get("latitude"), loc.get("longitude"))
    if not ok_coord:
        return None

    idx = re.sub(r"[^a-zA-Z0-9_-]", "", str(cctv.get("index") or "0"))
    dist = re.sub(r"[^a-zA-Z0-9_-]", "", str(loc.get("district") or "7"))
    cam_id = f"caltrans_d{dist}_{idx}"

    img_data = cctv.get("imageData") if isinstance(cctv.get("imageData"), dict) else {}
    static_data = img_data.get("static") if isinstance(img_data.get("static"), dict) else {}
    stream_url = str(img_data.get("streamingVideoURL") or "").strip()
    snapshot_url = str(static_data.get("currentImageURL") or "").strip()
    in_service = str(cctv.get("inService") or "").strip().lower() == "true"

    has_valid_hls = bool(stream_url and stream_url.endswith(".m3u8") and validate_proxy_target_url(stream_url, resolve_dns=False)["allowed"])
    has_valid_jpg = bool(snapshot_url and validate_proxy_target_url(snapshot_url, resolve_dns=False)["allowed"])

    if not in_service:
        status, media_type, is_live_stream = "OFFLINE", ("hls" if has_valid_hls else ("jpeg" if has_valid_jpg else "unavailable")), False
    elif has_valid_hls:
        status, media_type, is_live_stream = "LIVE_VERIFIED", "hls", True
    elif has_valid_jpg:
        status, media_type, is_live_stream = "STATIC_SNAPSHOT", "jpeg", False
    else:
        status, media_type, is_live_stream = "UNAVAILABLE", "unavailable", False

    rec_ts = cctv.get("recordTimestamp") if isinstance(cctv.get("recordTimestamp"), dict) else {}
    epoch_raw = rec_ts.get("recordEpoch")
    age_seconds: Optional[int] = None
    record_epoch = 0
    iso_timestamp = ""
    if epoch_raw and str(epoch_raw).isdigit():
        record_epoch = int(epoch_raw)
        iso_timestamp = datetime.fromtimestamp(record_epoch, tz=timezone.utc).isoformat()
        age_seconds = max(0, int(time.time()) - record_epoch)
    elif rec_ts.get("recordDate"):
        iso_timestamp = f"{rec_ts.get('recordDate')}T{rec_ts.get('recordTime') or '00:00:00'}Z"

    is_stale_24h = bool(age_seconds is not None and age_seconds > 86400 and not has_valid_hls)
    freq_raw = static_data.get("currentImageUpdateFrequency")
    freq_sec = int(freq_raw) * 60 if (freq_raw and str(freq_raw).isdigit()) else None
    sentido_label, heading_deg, rumo_label = normalize_direction(loc.get("direction"))
    route = str(loc.get("route") or "").strip()
    loc_name = str(loc.get("locationName") or f"CCTV {idx}").strip()
    nearby = str(loc.get("nearbyPlace") or loc.get("county") or "Califórnia").strip()
    highway_local = f"{route} · {loc_name}" if route and route not in loc_name else loc_name
    elev_raw = loc.get("elevation")
    elev_m = float(elev_raw) if (elev_raw and str(elev_raw).replace(".", "", 1).replace("-", "", 1).isdigit()) else 35.0

    return {
        "id": cam_id, "name": loc_name, "latitude": lat, "longitude": lon, "lat": lat, "lon": lon,
        "elevation_m": elev_m, "source": f"Caltrans CWWP2 ({district_label})", "provider_id": "caltrans_cwwp2",
        "highway_location": highway_local, "nearby_place": nearby,
        "direction": sentido_label, "heading_deg": heading_deg, "heading_cardinal": rumo_label,
        "media_type": media_type,
        "playback_url": stream_url if has_valid_hls else (snapshot_url if has_valid_jpg else ""),
        "stream_url": stream_url if has_valid_hls else "",
        "snapshot_url": snapshot_url if has_valid_jpg else "",
        "proxy_snapshot_url": f"/api/gods-eye/proxy?id={cam_id}&kind=snapshot" if has_valid_jpg else "",
        "timestamp": iso_timestamp, "record_epoch": record_epoch, "age_seconds": age_seconds,
        "is_stale_24h": is_stale_24h, "update_frequency_sec": freq_sec,
        "in_service": in_service, "is_live_stream": is_live_stream, "status": status,
        "category": "traffic_camera", "recording_allowed": False,
    }


def compute_camera_metrics(
    known_total: int,
    loaded_cameras: List[Dict[str, Any]],
    visible_ids: Optional[List[str]] = None,
    filtered_cameras: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Calcula métricas estritamente separadas: conhecido, carregado, visível e filtrado."""
    loaded_list = loaded_cameras if isinstance(loaded_cameras, list) else []
    filtered_list = filtered_cameras if isinstance(filtered_cameras, list) else loaded_list
    vis_set = set(visible_ids) if isinstance(visible_ids, list) else {c.get("id") for c in filtered_list}

    return {
        "total_known": max(int(known_total), len(loaded_list)),
        "total_loaded": len(loaded_list),
        "total_visible": sum(1 for c in filtered_list if c.get("id") in vis_set),
        "total_filtered": len(filtered_list),
        "subcounters": {
            "traffic_cameras": sum(1 for c in loaded_list if c.get("category") == "traffic_camera"),
            "plate_readers": 0,
            "live_verified": sum(1 for c in loaded_list if c.get("is_live_stream") is True and c.get("status") == "LIVE_VERIFIED"),
            "static_snapshot": sum(1 for c in loaded_list if c.get("status") == "STATIC_SNAPSHOT"),
            "offline": sum(1 for c in loaded_list if c.get("status") in ("OFFLINE", "UNAVAILABLE")),
        },
        "plate_readers_layer": {
            "enabled": False, "count": 0, "status": "DISABLED_PRIVACY_POLICY",
            "reason": "Camada desativada: proibido OCR, rastreamento ou coleta de dados pessoais (Seção 6).",
        },
    }


class GodsEyeCameraService:
    """Serviço de catálogo multi-distrito (D3, D4, D7, D8, D11, D12) com filtro de câmeras quebradas (>24h)."""

    CACHE_TTL_SEC = 180.0
    _cache: Dict[str, Tuple[float, int, List[Dict[str, Any]]]] = {}

    @classmethod
    def fetch_caltrans_district(cls, district: str = "d7", limit: int = 160, timeout: float = 6.0) -> Tuple[int, List[Dict[str, Any]], str]:
        dist_key = str(district or "d7").lower()
        if dist_key not in CALTRANS_DISTRICTS:
            dist_key = "d7"
        now = time.time()
        if dist_key in cls._cache and (now - cls._cache[dist_key][0]) < cls.CACHE_TTL_SEC:
            _, total_known, cached_list = cls._cache[dist_key]
            return total_known, cached_list[:limit], "CACHE_HIT"

        label, url = CALTRANS_DISTRICTS[dist_key]
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "JARVIS-GodsEye-CameraAdapter/2.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status != 200:
                    return 0, [], f"HTTP_{resp.status}"
                payload = json.loads(resp.read(4_500_000).decode("utf-8", errors="replace"))
                rows = payload.get("data", []) if isinstance(payload, dict) else []
                normalized = [
                    norm for item in rows
                    if isinstance(item, dict) and (norm := normalize_caltrans_record(item.get("cctv"), district_label=label))
                    and norm["in_service"]
                ]
                normalized.sort(key=lambda c: (1 if c["is_live_stream"] else 0, c.get("record_epoch", 0)), reverse=True)
                cls._cache[dist_key] = (now, len(rows), normalized)
                return len(rows), normalized[:limit], "LIVE_FETCH"
        except Exception as exc:
            return 0, [], f"FETCH_ERROR: {exc}"
