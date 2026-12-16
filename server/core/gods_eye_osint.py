"""
═══════════════════════════════════════════════════════════════════════════════════════════
J.A.R.V.I.S. CORE // OLHO DE DEUS — OSINT PÚBLICO, RADAR LAN/WI-FI & CÂMERAS AO VIVO (FASE 12)
═══════════════════════════════════════════════════════════════════════════════════════════
Unifica as capacidades de reconhecimento defensivo e inteligência de fontes abertas (OSINT):
  1. Radar LAN & Wi-Fi Real (integração com RealEthicalHackingLab.scan_real_lan_and_wifi + ARP/netsh).
  2. OSINT Público Legítimo (GitHub API, NPM Registry, Gravatar Hash, DNS/HTTP Security Headers).
  3. Telemetria Geoespacial / ADS-B pública (OpenSky / coordenadas locais configuradas) sem fabricar dados.
  4. Diretório de Câmeras Públicas Oficiais & Câmeras Locais Autorizadas (vault/local_cameras.json).
Limite de Qualidade: <= 350 linhas.
"""
from __future__ import annotations

import hashlib
import json
import re
import socket
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .gods_eye_cameras import (
    PROVIDER_DOCUMENTATION,
    GodsEyeCameraService,
    compute_camera_metrics,
    validate_coordinates,
    validate_proxy_target_url,
)


class GodsEyeOsintEngine:
    """
    Motor unificado 'Olho de Deus' para radar de rede local, OSINT de fontes públicas,
    telemetria geoespacial ADS-B e câmeras públicas/locais autorizadas.
    """

    DEFAULT_PORTS = (21, 22, 53, 80, 443, 3000, 3306, 5000, 5037, 5432, 6379, 8000, 8080, 8765)
    PUBLIC_CAMERAS: List[Dict[str, Any]] = [
        {"id": "pub_anapolis_radar", "name": "Anápolis-GO // Radar Meteorológico & Tráfego Clima (Ao Vivo)", "category": "public_weather", "stream_type": "iframe", "url": "https://embed.windy.com/embed.html?type=map&location=coordinates&metricRain=mm&metricTemp=%C2%B0C&metricWind=km/h&zoom=10&overlay=radar&product=radar&level=surface&lat=-16.3285&lon=-48.9534", "lat": -16.3285, "lon": -48.9534},
        {"id": "pub_sbgo_airport", "name": "Aeroporto Santa Genoveva (SBGO / Goiânia) // Corredor Aéreo & Vento", "category": "public_airport", "stream_type": "iframe", "url": "https://embed.windy.com/embed.html?type=map&location=coordinates&zoom=11&overlay=wind&product=ecmwf&lat=-16.6325&lon=-49.2211", "lat": -16.6325, "lon": -49.2211},
        {"id": "pub_sbbr_airport", "name": "Aeroporto Internacional de Brasília (SBBR) // Radar Satélite", "category": "public_airport", "stream_type": "iframe", "url": "https://embed.windy.com/embed.html?type=map&location=coordinates&zoom=11&overlay=satellite&product=satellite&lat=-15.8711&lon=-47.9186", "lat": -15.8711, "lon": -47.9186},
        {"id": "pub_iss_orbit", "name": "NASA ISS Live // Câmera Orbital Terrestre Oficial", "category": "public_orbital", "stream_type": "iframe", "url": "https://www.youtube.com/embed/P9C25Un7xaM?autoplay=1&mute=1", "lat": -15.7938, "lon": -47.8827},
    ]
    LOCAL_LAN_REGEX = re.compile(
        r"^(webcam://local|https?://(localhost|127\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+|26\.\d+\.\d+\.\d+)(:\d+)?(/.*)?)$",
        re.IGNORECASE,
    )

    def __init__(self, workspace_root: Optional[Path] = None):
        self.workspace_root = Path(workspace_root or Path(__file__).resolve().parents[2]).resolve()
        self.reports_dir = self.workspace_root / "vault" / "outputs" / "osint_reports"
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.local_cameras_path = self.workspace_root / "vault" / "local_cameras.json"

    @staticmethod
    def _http_get_json(url: str, timeout: float = 5.0) -> Optional[Any]:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "JARVIS-GodsEye-OSINT/12.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    return json.loads(resp.read().decode("utf-8", errors="replace"))
        except Exception:
            return None
        return None

    @staticmethod
    def _http_head_status(url: str, timeout: float = 4.0) -> int:
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "JARVIS-GodsEye-OSINT/12.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return int(resp.status)
        except urllib.error.HTTPError as e:
            return int(e.code)
        except Exception:
            return 0

    def _load_local_cameras(self) -> List[Dict[str, Any]]:
        if not self.local_cameras_path.exists():
            default_cams = [{"id": "loc_webcam_0", "name": "Câmera Local Autorizada (Webcam PC / Celular)", "category": "local_authorized", "stream_type": "webcam", "url": "webcam://local", "lat": -16.3285, "lon": -48.9534}]
            self.local_cameras_path.parent.mkdir(parents=True, exist_ok=True)
            self.local_cameras_path.write_text(json.dumps(default_cams, ensure_ascii=False, indent=2), encoding="utf-8")
            return default_cams
        try:
            data = json.loads(self.local_cameras_path.read_text(encoding="utf-8", errors="replace"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def list_cameras(self) -> Dict[str, Any]:
        local_cams = self._load_local_cameras()
        return {"public_cameras": self.PUBLIC_CAMERAS, "local_cameras": local_cams, "total_count": len(self.PUBLIC_CAMERAS) + len(local_cams), "storage_file": "vault/local_cameras.json"}

    def add_local_camera(self, name: str, url: str, lat: float = -16.3285, lon: float = -48.9534) -> Dict[str, Any]:
        """
        Registra uma câmera própria autorizada da rede local (URL HTTP/MJPEG LAN ou webcam://local)
        em vault/local_cameras.json. Bloqueia IPs externos privados de terceiros.
        """
        clean_name = (name or "Câmera Local LAN").strip()[:80]
        clean_url = (url or "").strip()
        if not clean_url or not self.LOCAL_LAN_REGEX.match(clean_url):
            raise ValueError(
                "Apenas URLs de câmeras próprias da rede local (192.168.x.x, 10.x.x.x, 127.0.0.1, localhost ou webcam://local) são permitidas."
            )
        cams = self._load_local_cameras()
        cam_id = "loc_" + hashlib.sha256(f"{clean_name}:{clean_url}".encode("utf-8")).hexdigest()[:8]
        stream_type = "webcam" if clean_url.lower().startswith("webcam://") else "mjpeg"
        entry = {
            "id": cam_id,
            "name": clean_name,
            "category": "local_authorized",
            "stream_type": stream_type,
            "url": clean_url,
            "lat": float(lat),
            "lon": float(lon),
            "created_at": datetime.now().isoformat(),
        }
        cams = [c for c in cams if c.get("url") != clean_url] + [entry]
        self.local_cameras_path.write_text(json.dumps(cams[-30:], ensure_ascii=False, indent=2), encoding="utf-8")
        return {"added": entry, "local_cameras": cams[-30:]}

    def scan_lan_and_wifi_radar(self) -> Dict[str, Any]:
        t0 = time.perf_counter()
        result: Dict[str, Any] = {
            "timestamp": datetime.now().isoformat(),
            "wifi_networks": [],
            "lan_devices": [],
            "host_ip": "127.0.0.1",
            "source": "native_arp_netsh",
        }
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.5)
            s.connect(("8.8.8.8", 80))
            result["host_ip"] = s.getsockname()[0]
            s.close()
        except Exception:
            pass

        try:
            try:
                from gemini_brain_core import RealEthicalHackingLab
            except ImportError:
                from server.gemini_brain_core import RealEthicalHackingLab
            lab_res = RealEthicalHackingLab.scan_real_lan_and_wifi()
            if isinstance(lab_res, dict):
                result["wifi_networks"] = lab_res.get("wifi_networks", [])
                result["lan_devices"] = lab_res.get("lan_devices", [])
                result["raw_summary"] = lab_res.get("raw_summary", "")
                result["source"] = "RealEthicalHackingLab.scan_real_lan_and_wifi"
        except Exception:
            pass

        if not result["lan_devices"]:
            try:
                proc = subprocess.run(
                    ["arp", "-a"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5.0
                )
                devices: List[Dict[str, str]] = []
                for line in (proc.stdout or "").splitlines():
                    m = re.search(r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F\-]{17})\s+(\w+)", line)
                    if m:
                        devices.append({"ip": m.group(1), "mac": m.group(2), "type": m.group(3)})
                result["lan_devices"] = devices[:60]
                result["raw_summary"] = (proc.stdout or "").strip()[:1500]
            except Exception as exc:
                result["error"] = str(exc)

        result["wifi_count"] = len(result["wifi_networks"])
        result["lan_count"] = len(result["lan_devices"])
        result["duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        return result

    def query_public_osint(self, query: str) -> Dict[str, Any]:
        q = (query or "").strip()
        if not q:
            raise ValueError("Parâmetro 'query' obrigatório para consulta OSINT.")
        t0 = time.perf_counter()
        is_email = "@" in q and "." in q.split("@")[-1]
        handle = q.split("@")[0] if is_email else re.sub(r"^https?://(www\.)?", "", q).split("/")[0]
        findings: List[Dict[str, Any]] = []

        gh_data = self._http_get_json(f"https://api.github.com/users/{urllib.parse.quote(handle)}", timeout=4.5)
        if isinstance(gh_data, dict) and gh_data.get("login"):
            findings.append({
                "source": "GitHub Public API",
                "status": "FOUND",
                "handle": gh_data.get("login"),
                "name": gh_data.get("name") or "",
                "public_repos": gh_data.get("public_repos", 0),
                "followers": gh_data.get("followers", 0),
                "profile_url": gh_data.get("html_url", ""),
            })

        npm_url = f"https://registry.npmjs.org/-/v1/search?text=maintainer:{urllib.parse.quote(handle)}&size=5"
        npm_data = self._http_get_json(npm_url, timeout=4.5)
        if isinstance(npm_data, dict) and npm_data.get("total", 0) > 0:
            pkgs = [o.get("package", {}).get("name") for o in npm_data.get("objects", [])[:5] if o.get("package", {}).get("name")]
            findings.append({"source": "NPM Registry", "status": "FOUND", "total_packages": int(npm_data["total"]), "sample_packages": pkgs})

        if is_email:
            md5_email = hashlib.md5(q.lower().encode("utf-8")).hexdigest()
            st = self._http_head_status(f"https://www.gravatar.com/avatar/{md5_email}?d=404", timeout=3.5)
            findings.append({"source": "Gravatar Hash Check", "status": "FOUND" if st == 200 else "NOT_FOUND", "email_md5": md5_email})
            xp_data = self._http_get_json(f"https://api.xposedornot.com/v1/check-email/{urllib.parse.quote(q)}", timeout=4.5)
            if isinstance(xp_data, dict) and xp_data.get("breaches"):
                findings.append({"source": "XposedOrNot Public Breach Index", "status": "BREACH_LISTED", "breaches": xp_data["breaches"][:10]})

        return {
            "query": q,
            "is_email": is_email,
            "normalized_handle": handle,
            "timestamp": datetime.now().isoformat(),
            "findings_count": len(findings),
            "findings": findings,
            "fabricated_data": False,
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def inspect_target_surface(self, target_host: str, ports: Optional[List[int]] = None) -> Dict[str, Any]:
        raw = (target_host or "127.0.0.1").strip()
        parsed = urllib.parse.urlparse(raw if "://" in raw else f"http://{raw}")
        hostname = parsed.hostname or "127.0.0.1"
        t0 = time.perf_counter()
        try:
            resolved_ip = socket.gethostbyname(hostname)
        except Exception:
            resolved_ip = hostname

        scan_ports = (ports or list(self.DEFAULT_PORTS))[:16]
        open_ports: List[int] = []
        for p in scan_ports:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                    sock.settimeout(0.35)
                    if sock.connect_ex((resolved_ip, int(p))) == 0:
                        open_ports.append(int(p))
            except Exception:
                continue

        headers_info: Dict[str, Any] = {}
        try:
            url = raw if "://" in raw else f"http://{hostname}"
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "JARVIS-GodsEye/12.0"})
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                headers_info = {
                    "http_status": resp.status,
                    "server": hdrs.get("server", "hidden"),
                    "strict_transport_security": "strict-transport-security" in hdrs,
                    "content_security_policy": "content-security-policy" in hdrs,
                    "x_frame_options": "x-frame-options" in hdrs,
                    "x_content_type_options": "x-content-type-options" in hdrs,
                }
        except Exception as exc:
            headers_info = {"http_probe_note": str(exc)}

        return {
            "target": hostname,
            "resolved_ip": resolved_ip,
            "open_ports": open_ports,
            "ports_tested": len(scan_ports),
            "security_headers": headers_info,
            "timestamp": datetime.now().isoformat(),
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def get_geospatial_telemetry(self, lat: float = -16.3285, lon: float = -48.9534) -> Dict[str, Any]:
        t0 = time.perf_counter()
        lamin, lamax, lomin, lomax = lat - 2.0, lat + 2.0, lon - 2.0, lon + 2.0
        opensky_url = f"https://opensky-network.org/api/states/all?lamin={lamin:.4f}&lomin={lomin:.4f}&lamax={lamax:.4f}&lomax={lomax:.4f}"
        adsb_states: List[Dict[str, Any]] = []
        adsb_source = "opensky_live"
        data = self._http_get_json(opensky_url, timeout=4.0)
        if isinstance(data, dict) and isinstance(data.get("states"), list):
            for st in data["states"][:25]:
                if isinstance(st, list) and len(st) >= 8:
                    adsb_states.append({"icao24": st[0], "callsign": (st[1] or "").strip(), "origin_country": st[2], "lon": st[5], "lat": st[6], "altitude_m": st[7]})
        else:
            adsb_source = "offline_or_rate_limited"
        cams = self.list_cameras()
        return {
            "center": {"lat": lat, "lon": lon, "region": "Anápolis-GO / Brasil Central"},
            "adsb_source": adsb_source,
            "aircraft_count": len(adsb_states),
            "aircraft": adsb_states,
            "cameras": cams,
            "fabricated_data": False,
            "timestamp": datetime.now().isoformat(),
            "duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def execute_action(
        self,
        action: str = "radar_lan_wifi",
        query: str = "",
        target_host: str = "127.0.0.1",
        lat: float = -16.3285,
        lon: float = -48.9534,
        camera_name: str = "",
        camera_url: str = "",
    ) -> Dict[str, Any]:
        act = (action or "radar_lan_wifi").strip().lower()
        if act in ("radar", "radar_lan_wifi", "nearby_radar"):
            return self.scan_lan_and_wifi_radar()
        if act in ("osint", "public_osint", "osint_dark"):
            return self.query_public_osint(query)
        if act in ("surface", "inspect_surface", "live_pentest"):
            return self.inspect_target_surface(target_host)
        if act in ("geospatial", "adsb", "gods_eye_map"):
            return self.get_geospatial_telemetry(lat=lat, lon=lon)
        if act in ("cameras", "list_cameras"):
            return self.list_cameras()
        if act in ("cameras_catalog", "orbital_cameras"):
            district = (query or "d7").strip().lower()
            known_total, cal_cams, fetch_state = GodsEyeCameraService.fetch_caltrans_district(district=district, limit=140)
            metrics = compute_camera_metrics(known_total=known_total, loaded_cameras=cal_cams)
            return {
                "district": district,
                "fetch_state": fetch_state,
                "providers": PROVIDER_DOCUMENTATION,
                "cameras": cal_cams,
                "metrics": metrics,
                "recording_enabled": False,
                "fabricated_data": False,
                "timestamp": datetime.now().isoformat(),
            }
        if act in ("validate_proxy", "proxy_validate"):
            return validate_proxy_target_url(camera_url or target_host, resolve_dns=True)
        if act in ("add_camera", "add_local_camera"):
            return self.add_local_camera(name=camera_name or query, url=camera_url or target_host, lat=lat, lon=lon)
        raise ValueError(f"Ação desconhecida no GodsEyeOsintEngine: {action}")
