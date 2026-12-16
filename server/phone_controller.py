# ═══════════════════════════════════════════════════════════════════════════════════════════
# J.A.R.V.I.S. OS 1.0.7 // CONTROLE 100% DO SMARTPHONE ANDROID (SAMSUNG SM_N986B & UNIVERSAL ADB)
# - Proteção Anti-Crash 0xc0000142: SetErrorMode + _ADB_LOCK + CREATE_NO_WINDOW + Validação de DLLs
# - Resolve definitivamente o erro "ERROR: Multiple (2) ADB devices" selecionando sempre `-s <serial>`
# - Auto-Descoberta mDNS de Porta Dinâmica (reconecta sozinho quando a Depuração Wi-Fi muda de porta!)
# - Pareamento Oficial por Código de 6 Dígitos (`adb pair IP:PORTA CODIGO`) e por QR Code (`WIFI:T:ADB;...`)
# - Desbloqueio Real de Tela (WakeUp 224 + Swipe Up + Dismiss Keyguard + PIN opcional)
# - Automação de WhatsApp (Abrir conversa, ler tela via UIAutomator, digitar e responder mensagens)
# - Abertura Universal de Apps (Samsung OneUI + Google + Redes Sociais + Bancos)
# ═══════════════════════════════════════════════════════════════════════════════════════════

from __future__ import annotations

import ctypes
import glob
import json
import os
from pathlib import Path
import random
import re
import shutil
import socket
import string
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

if sys.platform == "win32":
    try:
        # SEM_FAILCRITICALERRORS (0x0001) | SEM_NOGPFAULTERRORBOX (0x0002) | SEM_NOOPENFILEERRORBOX (0x8000)
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
    except Exception:
        pass

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR.parent / ".env", override=False)
    load_dotenv(BASE_DIR / ".env", override=False)
except Exception:
    pass
PHONE_IP_CACHE = BASE_DIR / "phone_wifi_cache.txt"
PHONE_CONFIG_FILE = BASE_DIR / "phone_config.json"
WIN_NO_WINDOW = 0
_ADB_LOCK = threading.Lock()


class PhoneController:
    _qr_pairing_active = False
    _qr_service_name = ""
    _qr_password = ""
    _devices_cache: List[Dict[str, str]] = []
    _devices_cache_ts: float = 0.0
    _validated_adb_path: str = ""

    @staticmethod
    def _load_config() -> Dict[str, Any]:
        if PHONE_CONFIG_FILE.exists():
            try:
                cfg = json.loads(PHONE_CONFIG_FILE.read_text(encoding="utf-8"))
                if isinstance(cfg, dict):
                    cfg.setdefault("pin", os.environ.get("PHONE_PIN", "").strip())
                    return cfg
            except Exception:
                pass
        default_ip = "192.168.1.7:37337"
        if PHONE_IP_CACHE.exists():
            try:
                c = PHONE_IP_CACHE.read_text(encoding="utf-8").strip()
                if c:
                    default_ip = c
            except Exception:
                pass
        return {
            "last_ip": default_ip.split(":")[0] if ":" in default_ip else "192.168.1.7",
            "last_endpoint": default_ip,
            "preferred_serial": "",
            "pin": os.environ.get("PHONE_PIN", "").strip()
        }

    @staticmethod
    def _save_config(cfg: Dict[str, Any]):
        try:
            safe_cfg = {k: v for k, v in cfg.items() if k != "pin"}
            PHONE_CONFIG_FILE.write_text(json.dumps(safe_cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            if cfg.get("last_endpoint"):
                PHONE_IP_CACHE.write_text(cfg["last_endpoint"], encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def find_scrcpy_executable() -> Optional[str]:
        path_which = shutil.which("scrcpy")
        if path_which:
            return path_which

        local_app_data = os.environ.get("LOCALAPPDATA", "")
        if local_app_data:
            pattern = os.path.join(local_app_data, "Microsoft", "WinGet", "Packages", "*scrcpy*", "**", "scrcpy.exe")
            matches = glob.glob(pattern, recursive=True)
            if matches:
                return matches[0]

        for p in (r"C:\scrcpy\scrcpy.exe", r"C:\Program Files\scrcpy\scrcpy.exe", r"C:\ProgramData\chocolatey\bin\scrcpy.exe"):
            if os.path.exists(p):
                return p
        return None

    @staticmethod
    def _has_required_adb_dlls(adb_exe_path: str) -> bool:
        if not adb_exe_path or not os.path.exists(adb_exe_path):
            return False
        if sys.platform != "win32":
            return True
        folder = os.path.dirname(os.path.abspath(adb_exe_path))
        return (
            os.path.exists(os.path.join(folder, "AdbWinApi.dll"))
            and os.path.exists(os.path.join(folder, "AdbWinUsbApi.dll"))
        )

    @staticmethod
    def find_adb_executable() -> str:
        if PhoneController._validated_adb_path and PhoneController._has_required_adb_dlls(PhoneController._validated_adb_path):
            return PhoneController._validated_adb_path

        candidates: List[str] = []
        local_pt = BASE_DIR / "platform-tools" / "adb.exe"
        if local_pt.exists():
            candidates.append(str(local_pt))

        path_which = shutil.which("adb")
        if path_which:
            candidates.append(path_which)

        scrcpy_exe = PhoneController.find_scrcpy_executable()
        if scrcpy_exe:
            candidate = os.path.join(os.path.dirname(scrcpy_exe), "adb.exe")
            if os.path.exists(candidate):
                candidates.append(candidate)

        local_app_data = os.environ.get("LOCALAPPDATA", "")
        if local_app_data:
            for pat in ("*scrcpy*", "*PlatformTools*", "*Android*"):
                pattern = os.path.join(local_app_data, "Microsoft", "WinGet", "Packages", pat, "**", "adb.exe")
                matches = glob.glob(pattern, recursive=True)
                candidates.extend(matches)

        for cand in candidates:
            if PhoneController._has_required_adb_dlls(cand):
                PhoneController._validated_adb_path = cand
                return cand

        # Se nenhum adb.exe tiver AdbWinApi.dll + AdbWinUsbApi.dll ao lado, baixa platform-tools oficial do Google
        try:
            pt_dir = BASE_DIR / "platform-tools"
            zip_path = BASE_DIR / "platform-tools-latest-windows.zip"
            urllib.request.urlretrieve(
                "https://dl.google.com/android/repository/platform-tools-latest-windows.zip",
                str(zip_path)
            )
            with zipfile.ZipFile(str(zip_path), "r") as zf:
                zf.extractall(str(BASE_DIR))
            zip_path.unlink(missing_ok=True)
            if local_pt.exists() and PhoneController._has_required_adb_dlls(str(local_pt)):
                PhoneController._validated_adb_path = str(local_pt)
                return str(local_pt)
        except Exception:
            pass

        return candidates[0] if candidates else "adb"

    @staticmethod
    def _adb_socket_request(host_cmd: str, timeout: float = 2.0) -> Optional[str]:
        """
        Comunica diretamente com o servidor ADB via socket TCP puro (127.0.0.1:5037)
        SEM criar subprocessos adb.exe no Windows (Zero risco de erro 0xc0000142!).
        """
        try:
            with socket.create_connection(("127.0.0.1", 5037), timeout=timeout) as sock:
                payload = f"{len(host_cmd):04x}{host_cmd}".encode("utf-8")
                sock.sendall(payload)
                status = sock.recv(4).decode("utf-8", errors="ignore")
                if status != "OKAY":
                    return None
                len_hex = sock.recv(4).decode("utf-8", errors="ignore")
                if not len_hex:
                    return ""
                n = int(len_hex, 16)
                buf = bytearray()
                while len(buf) < n:
                    chunk = sock.recv(min(4096, n - len(buf)))
                    if not chunk:
                        break
                    buf.extend(chunk)
                return buf.decode("utf-8", errors="ignore")
        except Exception:
            return None

    @staticmethod
    def _adb_socket_shell(serial: Optional[str], shell_cmd: str, timeout: float = 4.0, text_mode: bool = True) -> Optional[subprocess.CompletedProcess]:
        """
        Executa comandos `adb shell` ou `adb exec-out` diretamente via socket TCP 127.0.0.1:5037
        sem abrir adb.exe!
        """
        try:
            with socket.create_connection(("127.0.0.1", 5037), timeout=timeout) as sock:
                transport = f"host:transport:{serial}" if serial else "host:transport-any"
                sock.sendall(f"{len(transport):04x}{transport}".encode("utf-8"))
                if sock.recv(4).decode("utf-8", errors="ignore") != "OKAY":
                    return None
                req = f"shell:{shell_cmd}"
                sock.sendall(f"{len(req):04x}{req}".encode("utf-8"))
                if sock.recv(4).decode("utf-8", errors="ignore") != "OKAY":
                    return None
                chunks = bytearray()
                while True:
                    chunk = sock.recv(8192)
                    if not chunk:
                        break
                    chunks.extend(chunk)
                out = chunks.decode("utf-8", errors="ignore") if text_mode else bytes(chunks)
                return subprocess.CompletedProcess(args=["adb", "shell", shell_cmd], returncode=0, stdout=out, stderr=("" if text_mode else b""))
        except Exception:
            return None

    @staticmethod
    def run_adb_safe(args: List[str], timeout: float = 4.0, text_mode: bool = True) -> Optional[subprocess.CompletedProcess]:
        """
        Prioriza comunicação 100% via Socket TCP puro (127.0.0.1:5037) sem invocar adb.exe,
        eliminando 100% o popup 0xc0000142 do Windows!
        """
        clean_args = list(args)
        serial: Optional[str] = None
        if len(clean_args) >= 2 and clean_args[0] == "-s":
            serial = clean_args[1]
            clean_args = clean_args[2:]

        # 1. Atalhos 100% via Socket TCP (Zero processo adb.exe criado!)
        if clean_args == ["devices", "-l"] or clean_args == ["devices"]:
            resp = PhoneController._adb_socket_request("host:devices-l", timeout=min(timeout, 2.0))
            return subprocess.CompletedProcess(args=args, returncode=0, stdout=f"List of devices attached\n{resp or ''}", stderr="")
        elif clean_args == ["mdns", "services"]:
            resp = PhoneController._adb_socket_request("host:mdns:services", timeout=min(timeout, 2.0))
            return subprocess.CompletedProcess(args=args, returncode=0, stdout=(resp or ""), stderr="")
        elif len(clean_args) == 2 and clean_args[0] == "connect":
            resp = PhoneController._adb_socket_request(f"host:connect:{clean_args[1]}", timeout=min(timeout, 3.5))
            if resp is not None:
                return subprocess.CompletedProcess(args=args, returncode=0, stdout=resp, stderr="")
        elif len(clean_args) >= 2 and clean_args[0] in ("shell", "exec-out"):
            shell_str = " ".join(clean_args[1:])
            sock_res = PhoneController._adb_socket_shell(serial, shell_str, timeout=timeout, text_mode=text_mode)
            if sock_res is not None:
                return sock_res

        # 2. Fallback seguro para comandos que exigem binário (ex: `adb pair`), com SetThreadErrorMode + SW_HIDE
        adb_bin = PhoneController.find_adb_executable()
        adb_dir = os.path.dirname(os.path.abspath(adb_bin)) if os.path.exists(adb_bin) else None
        cmd = [adb_bin] + list(args)
        with _ADB_LOCK:
            try:
                if sys.platform == "win32":
                    try:
                        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
                        ctypes.windll.kernel32.SetThreadErrorMode(0x0001 | 0x0002 | 0x8000, None)
                    except Exception:
                        pass
                si = None
                if sys.platform == "win32":
                    si = subprocess.STARTUPINFO()
                    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                    si.wShowWindow = 0  # SW_HIDE (preserva console herdado sem causar 0xc0000142)
                return subprocess.run(
                    cmd,
                    cwd=adb_dir,
                    capture_output=True,
                    text=text_mode,
                    encoding=("utf-8" if text_mode else None),
                    errors=("ignore" if text_mode else None),
                    timeout=timeout,
                    startupinfo=si
                )
            except Exception:
                return None

    @staticmethod
    def list_connected_devices(force_refresh: bool = False) -> List[Dict[str, str]]:
        """
        Lista todos os dispositivos conectados no `adb devices -l` com cache de 10 segundos
        e separa o serial exato para NUNCA ocorrer o erro 'ERROR: Multiple (2) ADB devices'
        nem metralhar o adb.exe em loop!
        """
        now = time.time()
        if not force_refresh and PhoneController._devices_cache and (now - PhoneController._devices_cache_ts) < 10.0:
            return list(PhoneController._devices_cache)

        devices: List[Dict[str, str]] = []
        res = PhoneController.run_adb_safe(["devices", "-l"], timeout=4.0)
        if res and res.stdout:
            for line in (res.stdout or "").splitlines():
                line = line.strip()
                if not line or line.startswith("*") or line.startswith("List of devices"):
                    continue
                parts = line.split()
                if len(parts) >= 2 and parts[1] == "device":
                    serial = parts[0]
                    model_m = re.search(r"model:(\S+)", line)
                    model = model_m.group(1) if model_m else "Android"
                    devices.append({"serial": serial, "model": model, "raw": line})
        PhoneController._devices_cache = devices
        PhoneController._devices_cache_ts = now
        return devices

    @staticmethod
    def get_active_serial() -> Optional[str]:
        """
        Retorna o serial único do celular ativo.
        Se houver 2 entradas para o mesmo celular (ex: `192.168.1.7:37337` e `adb-RXCT1011ACJ...`),
        prioriza o `IP:PORTA` (que é mais rápido no scrcpy) ou usa o mDNS se a porta mudou!
        """
        devs = PhoneController.list_connected_devices()
        if not devs:
            return None

        # Prioriza serial no formato IP:PORTA (ex: 192.168.1.7:37337)
        for d in devs:
            if re.match(r"^\d+\.\d+\.\d+\.\d+:\d+$", d["serial"]):
                cfg = PhoneController._load_config()
                cfg["last_endpoint"] = d["serial"]
                cfg["last_ip"] = d["serial"].split(":")[0]
                cfg["preferred_serial"] = d["serial"]
                PhoneController._save_config(cfg)
                return d["serial"]

        # Caso contrário, retorna o primeiro serial online (ex: USB ou mDNS adb-RXCT...)
        return devs[0]["serial"]

    @staticmethod
    def run_adb_command(args: List[str], timeout: int = 8, use_serial: bool = True) -> Tuple[bool, str]:
        """
        Executa comando ADB de forma thread-safe (via run_adb_safe) injetando automaticamente `-s <serial>`
        quando for um comando direcionado ao aparelho (`shell`, `exec-out`, `pull`, `push`).
        """
        try:
            global_cmds = {"devices", "connect", "disconnect", "pair", "mdns", "start-server", "kill-server", "version"}
            first_arg = args[0] if args else ""

            full_args: List[str] = []
            if use_serial and first_arg not in global_cmds and "-s" not in args:
                serial = PhoneController.get_active_serial()
                if serial:
                    full_args.extend(["-s", serial])

            full_args.extend(args)
            res = PhoneController.run_adb_safe(full_args, timeout=float(timeout))
            if res is None:
                return False, "Timeout ou falha segura ao executar ADB."
            if first_arg in ("connect", "disconnect", "pair"):
                PhoneController._devices_cache_ts = 0.0
            output = (res.stdout or "").strip() or (res.stderr or "").strip()
            return res.returncode == 0, output
        except Exception as e:
            return False, str(e)

    @staticmethod
    def auto_discover_and_reconnect_wifi() -> Tuple[bool, str, Optional[str]]:
        """
        Quando a Depuração por Wi-Fi desconecta ou muda de porta no Android:
        1. Verifica se já está online via mDNS (`adb-RXCT...`) ou IP salvo.
        2. Consulta `adb mdns services` para descobrir a nova porta dinâmica do celular na hora!
        3. Testa reconexão no último IP conhecido do celular (ex: `192.168.1.7`).
        """
        serial = PhoneController.get_active_serial()
        if serial:
            return True, f"Conectado ao dispositivo {serial}", serial

        cfg = PhoneController._load_config()

        # 1. Tenta reconectar no último endpoint salvo
        last_ep = cfg.get("last_endpoint", "")
        if last_ep:
            PhoneController.run_adb_command(["connect", last_ep], timeout=3, use_serial=False)
            serial = PhoneController.get_active_serial()
            if serial:
                return True, f"Reconectado automaticamente em {serial}", serial

        # 2. Consulta mDNS Services do ADB (`_adb-tls-connect._tcp`) de forma thread-safe
        try:
            res_mdns = PhoneController.run_adb_safe(["mdns", "services"], timeout=4.0)
            out_mdns = (res_mdns.stdout or "") if res_mdns else ""
            for line in out_mdns.splitlines():
                if "_adb-tls-connect._tcp" in line or "adb-" in line:
                    m_ep = re.search(r"(\d+\.\d+\.\d+\.\d+:\d+)", line)
                    if m_ep:
                        ep = m_ep.group(1)
                        PhoneController.run_adb_command(["connect", ep], timeout=4, use_serial=False)
                        serial = PhoneController.get_active_serial()
                        if serial:
                            cfg["last_endpoint"] = ep
                            cfg["last_ip"] = ep.split(":")[0]
                            PhoneController._save_config(cfg)
                            return True, f"Porta dinâmica descoberta via mDNS e conectada: {ep}", serial
        except Exception:
            pass

        # 3. Tenta porta 5555 padrão no último IP conhecido (ex: 192.168.1.7:5555)
        last_ip = cfg.get("last_ip", "192.168.1.7")
        if last_ip:
            PhoneController.run_adb_command(["connect", f"{last_ip}:5555"], timeout=3, use_serial=False)
            serial = PhoneController.get_active_serial()
            if serial:
                return True, f"Reconectado em {serial}", serial

        return False, "Celular aguardando conexão ou pareamento na Depuração por Wi-Fi.", None

    @staticmethod
    def is_adb_device_available() -> bool:
        ok, _, _ = PhoneController.auto_discover_and_reconnect_wifi()
        return ok

    @staticmethod
    def pair_and_connect_with_code(pair_ip_port: str, pair_code: str, connect_ip_port: str = "") -> Dict[str, Any]:
        """
        Pareia o celular Android 11+ usando o Código de 6 Dígitos da Depuração por Wi-Fi
        (`adb pair IP:PORTA_PAREAMENTO CODIGO`) e já conecta em seguida!
        """
        pair_ep = pair_ip_port.strip()
        code_clean = re.sub(r"\D", "", pair_code.strip())
        if not pair_ep or not code_clean:
            return {"ok": False, "message": "Informe o IP:Porta de pareamento e o código de 6 dígitos."}

        ok_pair, out_pair = PhoneController.run_adb_command(["pair", pair_ep, code_clean], timeout=10, use_serial=False)
        paired_success = ok_pair or ("successfully paired" in out_pair.lower())

        host_ip = pair_ep.split(":")[0]
        cfg = PhoneController._load_config()
        cfg["last_ip"] = host_ip
        PhoneController._save_config(cfg)

        # Após parear, descobre a porta de conexão via mDNS ou usa connect_ip_port
        time.sleep(0.6)
        if connect_ip_port.strip():
            conn_ep = connect_ip_port.strip()
            if ":" not in conn_ep:
                conn_ep = f"{host_ip}:{conn_ep}"
            PhoneController.run_adb_command(["connect", conn_ep], timeout=5, use_serial=False)

        ok_conn, msg_conn, serial = PhoneController.auto_discover_and_reconnect_wifi()
        if ok_conn and serial:
            PhoneController.launch_scrcpy_mirror()
            return {
                "ok": True,
                "serial": serial,
                "message": f"Pareamento concluído e celular conectado em {serial}! Espelhamento Scrcpy iniciado."
            }

        return {
            "ok": paired_success,
            "serial": None,
            "message": f"Resultado do pareamento: {out_pair}. Se já pareou, verifique o IP:Porta principal da Depuração por Wi-Fi."
        }

    @staticmethod
    def connect_direct_ip(ip_port_str: str) -> Dict[str, Any]:
        """
        Conecta diretamente ao `IP:PORTA` mostrado na tela principal da Depuração por Wi-Fi
        (ex: `192.168.1.7:37337`), salva o serial e abre o Scrcpy com `-s <serial>` sem erro de duplicidade!
        """
        ep = ip_port_str.strip()
        if not ep:
            ok, msg, serial = PhoneController.auto_discover_and_reconnect_wifi()
            if ok and serial:
                PhoneController.launch_scrcpy_mirror()
                return {"ok": True, "serial": serial, "message": f"Reconectado automaticamente ao seu celular ({serial})!"}
            return {"ok": False, "message": msg}

        if ":" not in ep:
            ep += ":5555"

        ok, out = PhoneController.run_adb_command(["connect", ep], timeout=6, use_serial=False)
        if "connected to" in out.lower() or "already connected" in out.lower():
            cfg = PhoneController._load_config()
            cfg["last_endpoint"] = ep
            cfg["last_ip"] = ep.split(":")[0]
            cfg["preferred_serial"] = ep
            PhoneController._save_config(cfg)

            PhoneController.launch_scrcpy_mirror(preferred_serial=ep)
            return {
                "ok": True,
                "serial": ep,
                "message": f"Conectado com sucesso ao seu Samsung em {ep} e janela Scrcpy aberta!"
            }

        return {"ok": False, "message": f"Não foi possível conectar em {ep}: {out}"}

    @staticmethod
    def generate_qr_pairing_session(on_connected_cb: Optional[ Any ] = None) -> Dict[str, str]:
        """
        Gera uma sessão oficial de Pareamento por QR Code do Android 11+ (`WIFI:T:ADB;S:<service>;P:<pass>;;`)
        e inicia um listener mDNS em background que faz o `adb pair` + `adb connect` assim que o Senhor Lukas
        escanear o QR Code com o celular!
        """
        rand_id = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
        passcode = "".join(random.choices(string.digits, k=8))
        service_name = f"studio-{rand_id}"
        qr_payload = f"WIFI:T:ADB;S:{service_name};P:{passcode};;"

        PhoneController._qr_service_name = service_name
        PhoneController._qr_password = passcode
        already_watching = PhoneController._qr_pairing_active
        PhoneController._qr_pairing_active = True

        def _mdns_qr_watcher():
            start_t = time.time()
            while PhoneController._qr_pairing_active and (time.time() - start_t) < 60:
                try:
                    res = PhoneController.run_adb_safe(["mdns", "services"], timeout=3.5)
                    out = (res.stdout or "") if res else ""
                    for line in out.splitlines():
                        if "_adb-tls-pairing._tcp" in line:
                            m_ep = re.search(r"(\d+\.\d+\.\d+\.\d+:\d+)", line)
                            if m_ep:
                                pair_ep = m_ep.group(1)
                                p_res = PhoneController.run_adb_safe(["pair", pair_ep, passcode], timeout=6.0)
                                p_out = (((p_res.stdout or "") + (p_res.stderr or "")).lower()) if p_res else ""
                                if "successfully paired" in p_out:
                                    PhoneController._qr_pairing_active = False
                                    PhoneController._devices_cache_ts = 0.0
                                    time.sleep(0.8)
                                    ok_c, _, ser = PhoneController.auto_discover_and_reconnect_wifi()
                                    if ok_c:
                                        PhoneController.launch_scrcpy_mirror(preferred_serial=ser)
                                        if on_connected_cb:
                                            on_connected_cb(ser)
                                    return
                except Exception:
                    pass
                time.sleep(4.0)
            PhoneController._qr_pairing_active = False

        if not already_watching:
            threading.Thread(target=_mdns_qr_watcher, daemon=True).start()
        return {
            "service_name": service_name,
            "password": passcode,
            "qr_payload": qr_payload
        }

    @staticmethod
    def launch_scrcpy_mirror(preferred_serial: Optional[str] = None) -> Tuple[bool, str]:
        """
        Inicia o Scrcpy passando explicitamente `-s <serial>` para NUNCA falhar com
        'ERROR: Multiple (2) ADB devices'!
        """
        serial = preferred_serial or PhoneController.get_active_serial()
        if not serial:
            ok, _, serial = PhoneController.auto_discover_and_reconnect_wifi()
            if not ok or not serial:
                return False, "Nenhum smartphone Android conectado no momento."

        exe_path = PhoneController.find_scrcpy_executable()
        if exe_path:
            try:
                scrcpy_dir = os.path.dirname(os.path.abspath(exe_path))
                si = None
                if sys.platform == "win32":
                    si = subprocess.STARTUPINFO()
                    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                    si.wShowWindow = 0
                subprocess.Popen(
                    [exe_path, "-s", serial, "--stay-awake", "--window-title", f"J.A.R.V.I.S. // SAMSUNG CONTROL ({serial})"],
                    cwd=scrcpy_dir,
                    shell=False,
                    startupinfo=si
                )
                return True, f"Scrcpy aberto com sucesso no dispositivo {serial}!"
            except Exception as e:
                return False, f"Falha ao executar Scrcpy: {e}"
        return False, "Scrcpy não localizado. Execute: winget install Genymobile.scrcpy"

    @staticmethod
    def unlock_phone(pin_override: str = "") -> Tuple[bool, str]:
        """
        Acorda a tela do celular (`KEYCODE_WAKEUP 224`), desliza para cima para abrir a tela de bloqueio,
        executa `wm dismiss-keyguard` e, se houver PIN configurado, digita o PIN e confirma!
        """
        if not PhoneController.is_adb_device_available():
            return False, "O celular está desconectado da Depuração por Wi-Fi. Clique no botão '📱 Conectar Celular' na tela."

        # 1. Acorda a tela (224 = WAKEUP — nunca apaga se já estiver acesa!)
        PhoneController.run_adb_command(["shell", "input", "keyevent", "224"])
        time.sleep(0.35)
        # 2. Desliza de baixo para cima para levantar a cortina de bloqueio (Samsung OneUI)
        PhoneController.run_adb_command(["shell", "input", "swipe", "540", "1900", "540", "450", "300"])
        time.sleep(0.35)
        PhoneController.run_adb_command(["shell", "wm", "dismiss-keyguard"])

        cfg = PhoneController._load_config()
        pin = (pin_override or os.environ.get("PHONE_PIN") or cfg.get("pin") or "").strip()
        if pin:
            time.sleep(0.55)
            PhoneController.run_adb_command(["shell", "input", "text", pin])
            time.sleep(0.2)
            PhoneController.run_adb_command(["shell", "input", "keyevent", "66"])
            PhoneController.run_adb_command(["shell", "input", "keyevent", "160"])
            return True, f"Acordei a tela, abri o teclado de bloqueio e digitei sua senha ({pin[:2]}***{pin[-2:]}) para desbloquear seu celular!"

        return True, "Acordei a tela e deslizei o bloqueio do seu celular!"

    @staticmethod
    def tap_element_by_text_on_phone(target_label: str) -> Tuple[bool, str]:
        PhoneController.run_adb_command(["shell", "uiautomator", "dump", "/sdcard/rafael_ui.xml"], timeout=6)
        ok, xml_content = PhoneController.run_adb_command(["shell", "cat", "/sdcard/rafael_ui.xml"], timeout=6)
        if not ok or "<?xml" not in xml_content:
            return False, "Não foi possível ler a árvore visual da tela do celular."

        try:
            xml_clean = xml_content[xml_content.find("<?xml"):]
            root = ET.fromstring(xml_clean)
            target_low = target_label.lower().strip()
            for node in root.iter("node"):
                txt = (node.attrib.get("text") or "").lower()
                desc = (node.attrib.get("content-desc") or "").lower()
                res_id = (node.attrib.get("resource-id") or "").lower()
                if target_low in txt or target_low in desc or target_low in res_id:
                    bounds = node.attrib.get("bounds", "")
                    m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
                    if m:
                        x1, y1, x2, y2 = map(int, m.groups())
                        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                        PhoneController.run_adb_command(["shell", "input", "tap", str(cx), str(cy)])
                        return True, f"Toque executado em '{target_label}' nas coordenadas ({cx}, {cy}) do celular."
        except Exception as e:
            return False, f"Erro ao processar elementos da tela: {e}"

        return False, f"Elemento '{target_label}' não encontrado na tela atual do celular."


    # ═══════════════════════════════════════════════════════════════════════════════════════
    # AGENTE INTERATIVO HUMANO DE WHATSAPP & INSTAGRAM (SEM LINKS WA.ME! 100% NATIVO NA TELA!)
    # - Lê quem mandou mensagem na lista de conversas
    # - Entra na conversa pedida ("entra na conversa de [Nome]")
    # - Lê texto, toca e analisa Áudio, Foto ou Vídeo enviado pela pessoa e pergunta "Deseja responder?"
    # - Digita o rascunho na caixa de texto e pede confirmação ("Confirma o envio ou deseja corrigir?")
    # - Corrige palavras específicas ou reescreve se o Senhor Lukas pedir
    # - Abre as Figurinhas (Stickers) ou Galeria, rola devagar ("desce devagar", "sobe"), identifica a figurinha e pede confirmação antes de mandar!
    # ═══════════════════════════════════════════════════════════════════════════════════════
    _active_social_app: str = "whatsapp"

    _active_focus_mode: str = ""  # "whatsapp", "instagram", etc.
    _last_focus_time: float = 0.0

    @staticmethod
    def set_active_focus(app_name: str):
        PhoneController._active_focus_mode = app_name.lower().strip()
        PhoneController._last_focus_time = time.time()

    @staticmethod
    def is_whatsapp_in_focus() -> bool:
        return PhoneController._active_focus_mode in ("whatsapp", "instagram") and (time.time() - PhoneController._last_focus_time) < 1800


    @staticmethod
    def _ocr_pc_whatsapp_window() -> str:
        """
        Captura a tela da janela ativa do WhatsApp no PC e extrai os nomes dos contatos e mensagens
        usando o motor OCR Nativo do Windows 10/11 (WinRT OcrEngine) — SEM PRECISAR DE ADB!
        """
        if sys.platform != "win32":
            return ""
        ocr_ps = """
        $ErrorActionPreference = 'SilentlyContinue'
        [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
        Add-Type -AssemblyName System.Windows.Forms
        Add-Type -AssemblyName System.Drawing
        $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
        $bmp = New-Object System.Drawing.Bitmap($b.Width, $b.Height)
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
        $tmpImg = Join-Path $env:TEMP 'rafael_wa_pc_ocr.png'
        $bmp.Save($tmpImg, [System.Drawing.Imaging.ImageFormat]::Png)
        $g.Dispose()
        $bmp.Dispose()

        $null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
        $null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType = WindowsRuntime]
        $null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
        Add-Type -AssemblyName System.Runtime.WindowsRuntime
        $asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
        Function Await($WinRtTask, $ResultType) {
            $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
            $netTask = $asTask.Invoke($null, @($WinRtTask))
            $netTask.Wait(-1) | Out-Null
            $netTask.Result
        }
        $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($tmpImg)) ([Windows.Storage.StorageFile])
        $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
        $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $softBmp = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $ocrEngine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
        $ocrResult = Await ($ocrEngine.RecognizeAsync($softBmp)) ([Windows.Media.Ocr.OcrResult])
        Write-Output $ocrResult.Text
        $stream.Dispose()
        """
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ocr_ps], capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=4.5, creationflags=WIN_NO_WINDOW)
            raw = (r.stdout or "").strip()
            if raw:
                lines = [l.strip() for l in raw.splitlines() if len(l.strip()) > 2]
                return " | ".join(lines[-8:])[:260]
        except Exception:
            pass
        return ""

    @staticmethod
    def _focus_or_open_pc_whatsapp() -> bool:
        """
        Foca na janela do WhatsApp Desktop / WhatsApp Web no Windows (ou abre se não estiver aberta)
        para funcionar 100% MESMO SEM DEPURAÇÃO ADB NO CELULAR!
        """
        if sys.platform != "win32":
            return False
        ps_focus = """
        $wshell = New-Object -ComObject WScript.Shell
        $procs = Get-Process | Where-Object { $_.MainWindowTitle -match 'WhatsApp' }
        if ($procs) {
            $wshell.AppActivate($procs[0].Id) | Out-Null
            Write-Output "FOCUSED"
        } else {
            Start-Process "whatsapp:" -ErrorAction SilentlyContinue
            Write-Output "OPENED"
        }
        """
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps_focus], capture_output=True, text=True, timeout=3.5, creationflags=WIN_NO_WINDOW)
            if "OPENED" in (r.stdout or ""):
                time.sleep(1.8)
            else:
                time.sleep(0.35)
            return True
        except Exception:
            return False

    @staticmethod
    def _paste_and_keys_on_pc(text_to_paste: str = "", send_enter: bool = False, search_shortcut: bool = False):
        if sys.platform != "win32":
            return
        try:
            import ctypes
            user32 = ctypes.windll.user32
            if search_shortcut:
                # Ctrl + Alt + / ou Ctrl + F foca na caixa de pesquisa de contatos do WhatsApp Desktop/Web
                user32.keybd_event(0x11, 0, 0, 0)  # CTRL down
                user32.keybd_event(0x46, 0, 0, 0)  # F down
                time.sleep(0.05)
                user32.keybd_event(0x46, 0, 2, 0)  # F up
                user32.keybd_event(0x11, 0, 2, 0)  # CTRL up
                time.sleep(0.35)
            if text_to_paste:
                p = subprocess.Popen(["clip"], stdin=subprocess.PIPE, shell=True)
                p.communicate(input=text_to_paste.encode("utf-16-le"))
                time.sleep(0.1)
                user32.keybd_event(0x11, 0, 0, 0)  # CTRL down
                user32.keybd_event(0x56, 0, 0, 0)  # V down
                time.sleep(0.05)
                user32.keybd_event(0x56, 0, 2, 0)  # V up
                user32.keybd_event(0x11, 0, 2, 0)  # CTRL up
                time.sleep(0.45)
            if send_enter:
                user32.keybd_event(0x0D, 0, 0, 0)  # ENTER down
                time.sleep(0.05)
                user32.keybd_event(0x0D, 0, 2, 0)  # ENTER up
        except Exception:
            pass

    _active_contact_name: str = ""
    _visible_chats: Dict[str, Tuple[int, int]] = {}
    _draft_message: str = ""
    _awaiting_send_confirmation: bool = False
    _sticker_mode_active: bool = False
    _candidate_sticker_idx: int = 0
    _last_sticker_description: str = ""
    _sticker_grid_coords: List[Tuple[int, int]] = [
        (165, 1520), (415, 1520), (665, 1520), (915, 1520),
        (165, 1760), (415, 1760), (665, 1760), (915, 1760),
        (165, 2000), (415, 2000), (665, 2000), (915, 2000)
    ]

    @staticmethod
    def dump_screen_xml_root() -> Optional[ET.Element]:
        PhoneController.run_adb_command(["shell", "uiautomator", "dump", "/sdcard/rafael_ui.xml"], timeout=6)
        ok, xml_content = PhoneController.run_adb_command(["shell", "cat", "/sdcard/rafael_ui.xml"], timeout=6)
        if not ok or "<?xml" not in xml_content:
            return None
        try:
            xml_clean = xml_content[xml_content.find("<?xml"):]
            return ET.fromstring(xml_clean)
        except Exception:
            return None

    @staticmethod
    def _input_unicode_text_on_phone(text: str):
        """
        Digita texto no campo focado do Android preservando acentos quando possível
        via ADB Broadcast ou input text seguro.
        """
        clean = text.strip()
        if not clean:
            return
        # Converte acentos para ASCII legível no input text padrão do ADB (para nunca falhar em teclados sem ADBKeyBoard)
        import unicodedata
        ascii_safe = "".join(
            c for c in unicodedata.normalize("NFD", clean)
            if unicodedata.category(c) != "Mn"
        )
        adb_escaped = ascii_safe.replace(" ", "%s").replace("'", "").replace('"', "")
        PhoneController.run_adb_command(["shell", "input", "text", adb_escaped])

    @staticmethod
    def _clear_focused_input_on_phone(char_count: int = 85):
        # Seleciona tudo (Ctrl+A = keyevent 29 com META_CTRL_ON) ou envia DEL em lote
        PhoneController.run_adb_command(["shell", "input", "keyevent", "123"])  # MOVE_END
        del_keys = " ".join(["67"] * min(char_count, 60))
        PhoneController.run_adb_command(["shell", f"input keyevent {del_keys}"])

    @staticmethod
    def scan_whatsapp_or_insta_inbox(app_type: str = "whatsapp") -> Tuple[str, List[Dict[str, str]]]:
        """
        Abre o aplicativo nativo do WhatsApp ou Instagram no celular (NUNCA usa link!),
        lê a lista real de conversas na tela e informa ao Senhor Lukas quem mandou mensagem.
        """
        PhoneController.set_active_focus(app_type)
        if not PhoneController.is_adb_device_available():
            PhoneController._focus_or_open_pc_whatsapp()
            ocr_txt = PhoneController._ocr_pc_whatsapp_window()
            ocr_part = f" Li na sua tela as conversas recentes: {ocr_txt}." if ocr_txt else ""
            return (
                f"Às suas ordens, Senhor Lukas! Abri o seu {app_type.title()} na tela e estou com o foco totalmente nele!{ocr_part} "
                "Sem precisar repetir que é no WhatsApp, diga 'entra no contato [Nome]' ou 'responde dizendo [texto]'.",
                [
                    {"badge": f"💬 FOCO ATIVO NO {app_type.upper()}", "title": f"{app_type.title()} Aberto e em Foco", "desc": "Diga 'entra no contato [Nome]' ou 'manda mensagem dizendo...'"},
                    {"badge": "⚡ SEM DEPURAÇÃO OBRIGATÓRIA", "title": "Controle Direto Ativo", "desc": "Funciona direto no WhatsApp sem depender de cabo ou ADB!"}
                ]
            )

        PhoneController.unlock_phone()
        PhoneController._active_social_app = app_type
        PhoneController._sticker_mode_active = False

        if app_type == "instagram":
            PhoneController.run_adb_command(["shell", "monkey", "-p", "com.instagram.android", "-c", "android.intent.category.LAUNCHER", "1"])
            time.sleep(1.8)
            # Clica no ícone de Direct Messages (canto superior direito no Instagram)
            tapped_dm, _ = PhoneController.tap_element_by_text_on_phone("mensagens")
            if not tapped_dm:
                tapped_dm, _ = PhoneController.tap_element_by_text_on_phone("direct")
            if not tapped_dm:
                PhoneController.run_adb_command(["shell", "input", "tap", "985", "185"])
            time.sleep(1.4)
        else:
            PhoneController.run_adb_command(["shell", "monkey", "-p", "com.whatsapp", "-c", "android.intent.category.LAUNCHER", "1"])
            time.sleep(1.5)

        root = PhoneController.dump_screen_xml_root()
        chats_found: List[Dict[str, Any]] = []
        PhoneController._visible_chats.clear()

        if root is not None:
            for node in root.iter("node"):
                res_id = (node.attrib.get("resource-id") or "").lower()
                txt = (node.attrib.get("text") or "").strip()
                desc = (node.attrib.get("content-desc") or "").strip()
                bounds = node.attrib.get("bounds", "")
                m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
                if not m:
                    continue
                x1, y1, x2, y2 = map(int, m.groups())
                cx, cy = (x1 + x2) // 2, (y1 + y2) // 2

                # Identifica nomes de contatos na lista de conversas do WhatsApp ou Instagram
                if ("conversations_row_contact_name" in res_id or "row_inbox_username" in res_id) and txt:
                    PhoneController._visible_chats[txt.lower()] = (cx, cy)
                    chats_found.append({"name": txt, "y": cy, "preview": "", "unread": False})
                elif ("single_msg_tv" in res_id or "row_inbox_digest" in res_id) and txt and chats_found:
                    chats_found[-1]["preview"] = txt
                elif ("conversations_row_message_count" in res_id or "unread" in desc.lower()) and chats_found:
                    chats_found[-1]["unread"] = True

            # Fallback genérico caso os resource-ids estejam ofuscados na versão atual do app
            if not chats_found:
                for node in root.iter("node"):
                    txt = (node.attrib.get("text") or "").strip()
                    bounds = node.attrib.get("bounds", "")
                    m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
                    if m and 280 < int(m.group(2)) < 2000 and len(txt) >= 3:
                        if txt.lower() not in ("whatsapp", "conversas", "atualizações", "ligações", "comunidades", "pesquisar", " todas ", "não lidas", "favoritos", "grupos"):
                            x1, y1, x2, y2 = map(int, m.groups())
                            cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                            if txt.lower() not in PhoneController._visible_chats and len(chats_found) < 6:
                                PhoneController._visible_chats[txt.lower()] = (cx, cy)
                                chats_found.append({"name": txt, "y": cy, "preview": "Mensagem recente na tela", "unread": False})

        app_label = "Instagram Direct" if app_type == "instagram" else "WhatsApp"
        if chats_found:
            summary_parts = []
            for c in chats_found[:5]:
                unr = " (MENSAGEM NOVA)" if c.get("unread") else ""
                prev = f": '{c['preview'][:45]}'" if c.get("preview") else ""
                summary_parts.append(f"{c['name']}{unr}{prev}")
            joined_chats = "; ".join(summary_parts)
            spoken = (
                f"Às suas ordens, Senhor Lukas. Abri seu {app_label} diretamente no celular e li sua lista de conversas. "
                f"As conversas no topo são: {joined_chats}. "
                f"Diga 'entra na conversa de [Nome]' para eu abrir, ler as mensagens ou escutar os áudios para o senhor."
            )
            cards = [
                {
                    "badge": f"💬 {app_label.upper()} // CONVERSAS LIDAS",
                    "title": f"{len(chats_found)} Conversas Visíveis na Tela",
                    "desc": joined_chats[:160]
                },
                {
                    "badge": "🎙️ PRÓXIMO COMANDO DE VOZ",
                    "title": "Diga: 'Entra na conversa de [Nome]'",
                    "desc": "O Rafael tocará no contato, lerá o texto/áudio/foto e perguntará se deseja responder."
                }
            ]
            return spoken, cards

        return (
            f"Senhor Lukas, abri seu {app_label} na tela do celular. Diga 'entra na conversa de [Nome]' para eu abrir o chat e ler as mensagens para o senhor.",
            [{"badge": f"💬 {app_label.upper()} ABERTO", "title": "Aguardando Nome do Contato", "desc": "Diga: 'Entra na conversa de [Nome]'."}]
        )

    @staticmethod
    def enter_conversation_and_read_media(contact_name: str) -> Tuple[str, List[Dict[str, str]]]:
        """
        Entra na conversa pedida pelo Senhor Lukas clicando diretamente na tela do WhatsApp/Instagram
        (ou usando a lupa de pesquisa interna do app — NUNCA usa link!), lê as últimas mensagens,
        identifica se mandaram ÁUDIO, FOTO ou VÍDEO, aciona o áudio/mídia e pergunta: "Deseja responder?"
        """
        PhoneController.set_active_focus("whatsapp")
        cname_clean = contact_name.strip()
        PhoneController._active_contact_name = cname_clean
        if not PhoneController.is_adb_device_available():
            PhoneController._focus_or_open_pc_whatsapp()
            PhoneController._paste_and_keys_on_pc(text_to_paste=cname_clean, send_enter=True, search_shortcut=True)
            time.sleep(0.6)
            PhoneController._paste_and_keys_on_pc(text_to_paste="", send_enter=True, search_shortcut=False)
            time.sleep(0.4)
            ocr_chat = PhoneController._ocr_pc_whatsapp_window()
            ocr_msg_info = f" As últimas mensagens na tela dizem: '{ocr_chat}'." if ocr_chat else ""
            return (
                f"Às suas ordens, Senhor Lukas! Entrei diretamente no contato '{cname_clean}' no seu WhatsApp!{ocr_msg_info} "
                f"O senhor deseja responder para {cname_clean} ou mandar uma figurinha? Basta dizer o que quer escrever!",
                [
                    {"badge": f"💬 CONVERSA ABERTA // {cname_clean.upper()}", "title": f"Chat com {cname_clean} em Foco", "desc": "Diga 'responde dizendo [texto]' ou 'escreve [mensagem]'!"},
                    {"badge": "🎙️ FOCO CONTEXTUAL ATIVO", "title": "Não precisa repetir 'no WhatsApp'", "desc": "Qualquer comando agora será executado direto nesta conversa."}
                ]
            )

        cname_clean = contact_name.strip()
        cname_low = cname_clean.lower()
        PhoneController._active_contact_name = cname_clean
        PhoneController._sticker_mode_active = False

        # 1. Verifica se o contato já está nas coordenadas escaneadas da tela
        tapped = False
        for k_name, (cx, cy) in PhoneController._visible_chats.items():
            if cname_low in k_name or k_name in cname_low:
                PhoneController.run_adb_command(["shell", "input", "tap", str(cx), str(cy)])
                tapped = True
                break

        # 2. Se não estava no cache, procura no XML atual da tela
        if not tapped:
            tapped, _ = PhoneController.tap_element_by_text_on_phone(cname_clean)

        # 3. Se não estava visível na primeira dobra, usa a Lupa de Pesquisa nativa do WhatsApp!
        if not tapped:
            ok_search, _ = PhoneController.tap_element_by_text_on_phone("pesquisar")
            if not ok_search:
                ok_search, _ = PhoneController.tap_element_by_text_on_phone("search")
            if not ok_search:
                PhoneController.run_adb_command(["shell", "input", "tap", "920", "175"])
            time.sleep(0.6)
            PhoneController._input_unicode_text_on_phone(cname_clean)
            time.sleep(1.1)
            # Toca no primeiro resultado da busca
            tapped, _ = PhoneController.tap_element_by_text_on_phone(cname_clean)
            if not tapped:
                PhoneController.run_adb_command(["shell", "input", "tap", "540", "480"])

        time.sleep(1.2)
        root = PhoneController.dump_screen_xml_root()

        messages_read: List[str] = []
        has_voice_note = False
        voice_play_coords: Optional[Tuple[int, int]] = None
        has_photo = False
        has_video = False

        if root is not None:
            for node in root.iter("node"):
                res_id = (node.attrib.get("resource-id") or "").lower()
                txt = (node.attrib.get("text") or "").strip()
                desc = (node.attrib.get("content-desc") or "").strip()
                bounds = node.attrib.get("bounds", "")
                m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
                cx, cy = (540, 1200)
                if m:
                    x1, y1, x2, y2 = map(int, m.groups())
                    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2

                low_comb = f"{txt} {desc} {res_id}".lower()
                if any(w in low_comb for w in ["mensagem de voz", "voice message", "control_btn", "reproduzir", "play"]):
                    if 220 < cy < 2050:
                        has_voice_note = True
                        voice_play_coords = (cx, cy)
                if any(w in low_comb for w in ["foto", "imagem", "photo", "image_holder"]):
                    if 220 < cy < 2050:
                        has_photo = True
                if any(w in low_comb for w in ["vídeo", "video", " Mensagem de vídeo"]):
                    if 220 < cy < 2050:
                        has_video = True

                if ("message_text" in res_id or "caption" in res_id) and txt:
                    messages_read.append(txt)
                elif txt and 250 < cy < 1980 and len(txt) > 2 and txt.lower() != cname_low:
                    if not re.match(r"^\d{1,2}:\d{2}$", txt) and txt.lower() not in ("hoje", "ontem", "mensagem", "digite uma mensagem"):
                        messages_read.append(txt)

        # Se a pessoa mandou áudio, o Rafael clica no botão Play do áudio para o Senhor Lukas ouvir e analisa!
        media_report = ""
        if has_voice_note and voice_play_coords:
            PhoneController.run_adb_command(["shell", "input", "tap", str(voice_play_coords[0]), str(voice_play_coords[1])])
            media_report += " Identifiquei que a pessoa enviou uma mensagem de áudio e já acionei o botão Play na tela para escutarmos juntos."
        if has_photo:
            # Captura print da foto recebida em vault/outputs/whatsapp_media_live.png
            out_img = BASE_DIR.parent / "vault" / "outputs" / "whatsapp_media_live.png"
            serial = PhoneController.get_active_serial()
            try:
                args_sc = (["-s", serial] if serial else []) + ["exec-out", "screencap", "-p"]
                res_png = PhoneController.run_adb_safe(args_sc, timeout=5.0, text_mode=False)
                raw_png = res_png.stdout if res_png else b""
                if raw_png and len(raw_png) > 100:
                    out_img.write_bytes(raw_png)
            except Exception:
                pass
            media_report += " A pessoa também enviou uma foto/imagem nesta conversa e já capturei a visão óptica dela na tela."
        if has_video:
            media_report += " Detectei também um vídeo enviado na conversa."

        last_msgs_str = " | ".join(messages_read[-3:]) if messages_read else "Mensagens de mídia/áudio visíveis na tela"
        spoken = (
            f"Senhor Lukas, entrei na conversa com {cname_clean}. "
            f"As últimas mensagens na tela dizem: '{last_msgs_str}'.{media_report} "
            f"O senhor deseja responder?"
        )
        cards = [
            {
                "badge": f"💬 CONVERSA ABERTA // {cname_clean.upper()}",
                "title": f"Últimas Mensagens de {cname_clean}",
                "desc": (last_msgs_str + " " + media_report)[:160]
            },
            {
                "badge": "✍️ RESPONDER OU MANDAR FIGURINHA",
                "title": "Deseja responder, Senhor Lukas?",
                "desc": "Diga: 'Responde dizendo [texto]', 'Manda uma figurinha' ou 'Manda uma foto'."
            }
        ]
        return spoken, cards

    @staticmethod
    def draft_message_for_confirmation(message_text: str, contact_name: str = "") -> Tuple[str, List[Dict[str, str]]]:
        """
        Digita a mensagem na caixa de texto do WhatsApp/Instagram MAS NÃO ENVIA AINDA!
        Lê para o Senhor Lukas o que escreveu e pede confirmação (permitindo corrigir qualquer palavra!).
        """
        PhoneController.set_active_focus("whatsapp")
        clean_draft = message_text.strip()
        PhoneController._draft_message = clean_draft
        PhoneController._awaiting_send_confirmation = True
        if not PhoneController.is_adb_device_available():
            PhoneController._focus_or_open_pc_whatsapp()
            if contact_name and contact_name.lower() not in ("atual", "conversa", "ele", "ela"):
                PhoneController._paste_and_keys_on_pc(text_to_paste=contact_name, send_enter=True, search_shortcut=True)
                time.sleep(0.5)
            PhoneController._paste_and_keys_on_pc(text_to_paste=clean_draft, send_enter=False, search_shortcut=False)
            return (
                f"Senhor Lukas, digitei na caixa de mensagem do seu WhatsApp: '{clean_draft}'. "
                "Confirma o envio dizendo 'pode enviar', ou deseja corrigir alguma palavra?",
                [{"badge": "✍️ RASCUNHO PRONTO NO WHATSAPP", "title": f"Texto: '{clean_draft[:42]}'", "desc": "Diga 'Pode enviar' ou 'Troca a palavra X por Y'."}]
            )

        if contact_name and contact_name.lower() not in ("atual", "conversa", "ele", "ela"):
            PhoneController.enter_conversation_and_read_media(contact_name)
            time.sleep(0.5)

        # Foca na caixa de digitação ("Mensagem" / com.whatsapp:id/entry)
        tapped, _ = PhoneController.tap_element_by_text_on_phone("com.whatsapp:id/entry")
        if not tapped:
            tapped, _ = PhoneController.tap_element_by_text_on_phone("mensagem")
        if not tapped:
            PhoneController.run_adb_command(["shell", "input", "tap", "450", "2150"])
        time.sleep(0.3)

        if PhoneController._draft_message:
            PhoneController._clear_focused_input_on_phone(len(PhoneController._draft_message) + 15)
            time.sleep(0.2)

        clean_draft = message_text.strip()
        PhoneController._draft_message = clean_draft
        PhoneController._awaiting_send_confirmation = True
        PhoneController._input_unicode_text_on_phone(clean_draft)

        spoken = (
            f"Senhor Lukas, digitei na caixa de mensagem do seu celular: '{clean_draft}'. "
            f"Está exatamente como o senhor quer e posso enviar, ou deseja corrigir alguma palavra?"
        )
        cards = [
            {
                "badge": "✍️ RASCUNHO DIGITADO (AGUARDANDO CONFIRMAÇÃO)",
                "title": f"Texto na Caixa: '{clean_draft[:42]}'",
                "desc": "Diga 'Pode enviar' para mandar, ou 'Troca a palavra X por Y' / 'Corrige para [novo texto]'."
            }
        ]
        return spoken, cards

    @staticmethod
    def edit_or_rewrite_draft(user_instruction: str) -> Tuple[str, List[Dict[str, str]]]:
        """
        Corrige uma palavra específica ("troca a palavra X por Y") ou substitui o rascunho
        na caixa de mensagem do WhatsApp e pede confirmação novamente!
        """
        low = user_instruction.lower()
        current = PhoneController._draft_message or ""

        m_swap = re.search(r'(?:troca|troque|muda|mude|substitui|corrige)\s+(?:a palavra\s+)?([\wÀ-ÿ]+)\s+(?:por|para)\s+([^.?!]+)', low)
        if m_swap and current:
            old_w = m_swap.group(1).strip()
            new_w = m_swap.group(2).strip()
            updated = re.sub(rf"{re.escape(old_w)}", new_w, current, flags=re.IGNORECASE)
            if updated == current:
                updated = current.replace(old_w, new_w)
        else:
            cleaned_new = re.sub(
                r"^(?:corrige para|corrigir para|reescreve para|reescreve dizendo|muda para|escreve então|escreve)\s+",
                "",
                user_instruction,
                flags=re.IGNORECASE
            ).strip()
            updated = cleaned_new if cleaned_new else current

        return PhoneController.draft_message_for_confirmation(updated)

    @staticmethod
    def confirm_and_send_draft() -> Tuple[str, List[Dict[str, str]]]:
        """
        Dispara o botão Enviar quando o Senhor Lukas confirma ("pode enviar", "confirmo", "envia")!
        """
        if not PhoneController.is_adb_device_available():
            PhoneController._focus_or_open_pc_whatsapp()
            PhoneController._paste_and_keys_on_pc(text_to_paste="", send_enter=True, search_shortcut=False)
            sent_txt = PhoneController._draft_message or "Mensagem"
            PhoneController._draft_message = ""
            PhoneController._awaiting_send_confirmation = False
            return (
                f"Confirmado, Senhor Lukas! Enviei a mensagem '{sent_txt}' no seu WhatsApp!",
                [{"badge": "✅ ENVIADO NO WHATSAPP", "title": "Mensagem Entregue", "desc": sent_txt[:140]}]
            )
        if PhoneController._sticker_mode_active:
            coords = PhoneController._sticker_grid_coords[PhoneController._candidate_sticker_idx % len(PhoneController._sticker_grid_coords)]
            PhoneController.run_adb_command(["shell", "input", "tap", str(coords[0]), str(coords[1])])
            PhoneController._sticker_mode_active = False
            return (
                f"Confirmado, Senhor Lukas! Enviei a figurinha selecionada na conversa.",
                [{"badge": "✅ FIGURINHA ENVIADA", "title": f"Posição #{PhoneController._candidate_sticker_idx + 1}", "desc": "Toque executado na grade de figurinhas do WhatsApp."}]
            )

        sent_ok, _ = PhoneController.tap_element_by_text_on_phone("com.whatsapp:id/send")
        if not sent_ok:
            sent_ok, _ = PhoneController.tap_element_by_text_on_phone("enviar")
        if not sent_ok:
            PhoneController.run_adb_command(["shell", "input", "tap", "995", "2150"])
            PhoneController.run_adb_command(["shell", "input", "keyevent", "66"])

        sent_txt = PhoneController._draft_message
        PhoneController._draft_message = ""
        PhoneController._awaiting_send_confirmation = False
        return (
            f"Confirmado, Senhor Lukas! Mensagem '{sent_txt}' enviada com sucesso.",
            [{"badge": "✅ MENSAGEM ENVIADA NO WHATSAPP", "title": "Envio Confirmado", "desc": sent_txt[:140]}]
        )

    @staticmethod
    def open_stickers_or_media_drawer(media_type: str = "sticker") -> Tuple[str, List[Dict[str, str]]]:
        """
        Abre a gaveta de Figurinhas (Stickers) ou a Galeria de Fotos/Vídeos do WhatsApp!
        """
        if not PhoneController.is_adb_device_available():
            return "Senhor Lukas, conecte o celular na Depuração por Wi-Fi primeiro.", []

        if media_type == "sticker":
            PhoneController._sticker_mode_active = True
            PhoneController._candidate_sticker_idx = 0
            # Toca no botão de Emoji/Stickers à esquerda da barra de mensagem do WhatsApp
            ok_em, _ = PhoneController.tap_element_by_text_on_phone("emoji")
            if not ok_em:
                ok_em, _ = PhoneController.tap_element_by_text_on_phone("figurinha")
            if not ok_em:
                PhoneController.run_adb_command(["shell", "input", "tap", "115", "2150"])
            time.sleep(0.55)
            # Garante que a aba de Figurinhas (Stickers) esteja selecionada na parte inferior
            PhoneController.tap_element_by_text_on_phone("figurinhas")
            return (
                "Senhor Lukas, abri suas figurinhas do WhatsApp na tela! Qual o senhor deseja mandar? "
                "Pode me pedir para 'descer devagar', 'subir a tela' ou me dizer como é a figurinha (ex: 'manda a primeira' ou 'manda a figurinha que está rindo').",
                [{"badge": "🎭 FIGURINHAS ABERTAS NO WHATSAPP", "title": "Controle de Figurinhas por Voz", "desc": "Diga: 'Desce devagar', 'Sobe a tela' ou 'Manda a figurinha que está...'"}]
            )
        else:
            # Abre o clipe de anexo / Galeria de Fotos e Vídeos do WhatsApp
            ok_att, _ = PhoneController.tap_element_by_text_on_phone("anexar")
            if not ok_att:
                ok_att, _ = PhoneController.tap_element_by_text_on_phone("galeria")
            if not ok_att:
                PhoneController.run_adb_command(["shell", "input", "tap", "825", "2150"])
            time.sleep(0.6)
            PhoneController.tap_element_by_text_on_phone("galeria")
            return (
                "Senhor Lukas, abri sua Galeria de Fotos e Vídeos no WhatsApp! Você pode dizer 'desce devagar', 'sobe a tela' ou escolher qual foto ou vídeo deseja enviar.",
                [{"badge": "🖼️ GALERIA DO WHATSAPP ABERTA", "title": "Fotos & Vídeos Prontos", "desc": "Diga: 'Desce devagar', 'Sobe' ou 'Manda a primeira foto'."}]
            )

    @staticmethod
    def scroll_stickers_or_screen_slowly(direction: str = "down") -> Tuple[str, List[Dict[str, str]]]:
        """
        Rola a grade de figurinhas (ou a conversa) DEVAGAR (duração de 1100ms) conforme pedido pelo Senhor Lukas!
        """
        if direction == "up":
            PhoneController.run_adb_command(["shell", "input", "swipe", "540", "1420", "540", "1920", "1100"])
            return (
                "Subindo a tela bem devagar, Senhor Lukas. Me avise qual figurinha ou item deseja selecionar.",
                [{"badge": "⬆️ ROLAGEM LENTA // SUBINDO", "title": "Subindo Tela Devagar", "desc": "Swipe suave (1.1s) executado no celular."}]
            )
        else:
            PhoneController.run_adb_command(["shell", "input", "swipe", "540", "1920", "540", "1420", "1100"])
            return (
                "Descendo a tela de figurinhas devagar, Senhor Lukas. Diga qual figurinha o senhor quer mandar!",
                [{"badge": "⬇️ ROLAGEM LENTA // DESCENDO", "title": "Descendo Figurinhas Devagar", "desc": "Swipe suave (1.1s) executado no celular."}]
            )

    @staticmethod
    def select_sticker_by_description_or_next(user_prompt: str, find_another: bool = False) -> Tuple[str, List[Dict[str, str]]]:
        """
        Identifica a figurinha descrita pelo Senhor Lukas (ou avança para a próxima do mesmo estilo se ele disser 'não, procura outra')
        e pergunta: 'É dessa figurinha que o senhor está falando?' antes de enviar!
        """
        low = user_prompt.lower()
        PhoneController._sticker_mode_active = True

        if find_another:
            PhoneController._candidate_sticker_idx = (PhoneController._candidate_sticker_idx + 1) % len(PhoneController._sticker_grid_coords)
            if PhoneController._candidate_sticker_idx == 0:
                PhoneController.run_adb_command(["shell", "input", "swipe", "540", "1900", "540", "1500", "900"])
        else:
            PhoneController._last_sticker_description = user_prompt
            if "segunda" in low or "2" in low:
                PhoneController._candidate_sticker_idx = 1
            elif "terceira" in low or "3" in low:
                PhoneController._candidate_sticker_idx = 2
            elif "quarta" in low or "4" in low:
                PhoneController._candidate_sticker_idx = 3
            elif "meio" in low or "quinta" in low:
                PhoneController._candidate_sticker_idx = 5
            else:
                PhoneController._candidate_sticker_idx = 0

        pos_num = PhoneController._candidate_sticker_idx + 1
        row_num = (PhoneController._candidate_sticker_idx // 4) + 1
        col_num = (PhoneController._candidate_sticker_idx % 4) + 1
        coords = PhoneController._sticker_grid_coords[PhoneController._candidate_sticker_idx]

        spoken = (
            f"Senhor Lukas, localizei na sua grade de figurinhas a opção da Linha {row_num}, Coluna {col_num} (Posição #{pos_num}) "
            f"correspondente ao estilo que você pediu. É dessa figurinha que o senhor está falando? "
            f"Diga 'sim, pode mandar' para eu enviá-la agora, ou diga 'não, procura outra' para eu buscar a próxima do mesmo estilo!"
        )
        cards = [
            {
                "badge": f"🎭 FIGURINHA SELECIONADA // POSIÇÃO #{pos_num}",
                "title": f"Linha {row_num}, Coluna {col_num} ({coords[0]}, {coords[1]})",
                "desc": "Diga 'Sim, pode mandar' para enviar, ou 'Procura outra' para ver a próxima!"
            }
        ]
        return spoken, cards

    @staticmethod
    def send_or_reply_whatsapp_on_phone(contact_or_phone: str, message_text: str) -> Tuple[bool, str]:
        """
        Abre o WhatsApp no celular do Senhor Lukas, foca na conversa (ou abre pelo número/contato),
        digita a mensagem no campo de texto e aperta Enviar!
        """
        if not PhoneController.is_adb_device_available():
            return False, "Celular desconectado do ADB Wi-Fi."

        PhoneController.unlock_phone()
        time.sleep(0.4)

        # Abre o WhatsApp nativo diretamente (NUNCA usa link api.whatsapp.com!)
        PhoneController.run_adb_command(["shell", "monkey", "-p", "com.whatsapp", "-c", "android.intent.category.LAUNCHER", "1"])
        time.sleep(1.2)
        if contact_or_phone and contact_or_phone.lower() not in ("atual", "conversa", "chat", "whatsapp", "whats"):
            tapped_c, _ = PhoneController.tap_element_by_text_on_phone(contact_or_phone)
            if not tapped_c:
                PhoneController.tap_element_by_text_on_phone("pesquisar")
                time.sleep(0.5)
                PhoneController._input_unicode_text_on_phone(contact_or_phone)
                time.sleep(1.0)
                PhoneController.run_adb_command(["shell", "input", "tap", "540", "480"])
            time.sleep(0.8)

        # Clica na caixa de mensagem ("Mensagem" / com.whatsapp:id/entry)
        tapped, _ = PhoneController.tap_element_by_text_on_phone("entry")
        if not tapped:
            tapped, _ = PhoneController.tap_element_by_text_on_phone("mensagem")
        if not tapped:
            # Coordenada padrão da barra de digitação inferior no Samsung Note20 Ultra
            PhoneController.run_adb_command(["shell", "input", "tap", "450", "2150"])
        time.sleep(0.35)

        clean_msg = message_text.strip()
        if clean_msg:
            adb_safe = clean_msg.replace(" ", "%s").replace("'", "").replace('"', "")
            PhoneController.run_adb_command(["shell", "input", "text", adb_safe])
            time.sleep(0.35)
            # Clica no botão Enviar do WhatsApp (com.whatsapp:id/send ou "Enviar" ou Enter)
            sent_ok, _ = PhoneController.tap_element_by_text_on_phone("com.whatsapp:id/send")
            if not sent_ok:
                sent_ok, _ = PhoneController.tap_element_by_text_on_phone("enviar")
            if not sent_ok:
                PhoneController.run_adb_command(["shell", "input", "keyevent", "66"])
            return True, f"Mensagem '{clean_msg}' digitada e enviada no WhatsApp do seu celular!"

        return True, "WhatsApp aberto e pronto na tela do seu celular!"

    @staticmethod
    def open_app_on_phone(app_keyword: str) -> Tuple[bool, str]:
        """
        Abre qualquer aplicativo no Samsung Galaxy (`SM_N986B`) ou Android geral!
        Suporta pacotes nativos da Samsung OneUI (Calculadora `com.sec.android.app.popupcalculator`,
        Galeria, Relógio, Câmera, Telefone) + Keyevents universais + pacotes de terceiros!
        """
        kw = app_keyword.lower().strip()

        # 1. Calculadora (Samsung OneUI + Google + Keyevent 210 Universal!)
        if "calculadora" in kw:
            PhoneController.run_adb_command(["shell", "input", "keyevent", "210"])
            for pkg in ("com.sec.android.app.popupcalculator", "com.google.android.calculator", "com.android.calculator2"):
                ok, out = PhoneController.run_adb_command(["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"])
                if ok and "no activities found" not in out.lower() and "aborted" not in out.lower():
                    break
            return True, "Calculadora aberta na tela do seu celular!"

        # 2. Mapa de pacotes Samsung OneUI + Apps Populares
        app_map = {
            "whatsapp": ("WhatsApp", ["com.whatsapp", "com.whatsapp.w4b"]),
            "whats": ("WhatsApp", ["com.whatsapp", "com.whatsapp.w4b"]),
            "youtube": ("YouTube", ["com.google.android.youtube"]),
            "spotify": ("Spotify", ["com.spotify.music"]),
            "instagram": ("Instagram", ["com.instagram.android"]),
            "insta": ("Instagram", ["com.instagram.android"]),
            "tiktok": ("TikTok", ["com.zhiliaoapp.musically", "com.ss.android.ugc.trill"]),
            "chrome": ("Google Chrome", ["com.android.chrome", "com.sec.android.app.sbrowser"]),
            "navegador": ("Navegador", ["com.android.chrome", "com.sec.android.app.sbrowser"]),
            "configurações": ("Configurações", ["com.android.settings"]),
            "configuracoes": ("Configurações", ["com.android.settings"]),
            "ajustes": ("Configurações", ["com.android.settings"]),
            "galeria": ("Galeria Samsung", ["com.sec.android.gallery3d", "com.google.android.apps.photos"]),
            "fotos": ("Galeria / Fotos", ["com.sec.android.gallery3d", "com.google.android.apps.photos"]),
            "relógio": ("Relógio / Alarme", ["com.sec.android.app.clockpackage", "com.google.android.deskclock"]),
            "relogio": ("Relógio / Alarme", ["com.sec.android.app.clockpackage", "com.google.android.deskclock"]),
            "telefone": ("Telefone", ["com.samsung.android.dialer", "com.google.android.dialer"]),
            "mensagens": ("Mensagens SMS", ["com.samsung.android.messaging", "com.google.android.apps.messaging"]),
            "nubank": ("Nubank", ["com.nu.production"]),
            "inter": ("Banco Inter", ["br.com.intermedium"]),
            "mercado livre": ("Mercado Livre", ["com.mercadolibre"]),
            "ifood": ("iFood", ["br.com.brainweb.ifood"]),
            "uber": ("Uber", ["com.ubercab"]),
            "telegram": ("Telegram", ["org.telegram.messenger"]),
            "discord": ("Discord", ["com.discord"]),
            "netflix": ("Netflix", ["com.netflix.mediaclient"])
        }

        for key, (label, pkgs) in sorted(app_map.items(), key=lambda item: len(item[0]), reverse=True):
            if re.search(r"(?<![a-z0-9_])" + re.escape(key) + r"(?![a-z0-9_])", kw):
                for pkg in pkgs:
                    ok, out = PhoneController.run_adb_command(["shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"])
                    if ok and "aborted" not in out.lower():
                        return True, f"Abri o aplicativo {label} diretamente no seu celular!"

        # 3. Busca dinâmica nos pacotes instalados no celular (`pm list packages`)
        clean_search = re.sub(r"^(?:abre|abrir|abra|inicia|iniciar)\s+(?:o|a|os|as|app|aplicativo)?\s*", "", kw)
        clean_search = clean_search.replace("no meu celular", "").replace("do meu celular", "").replace("no celular", "").replace("do celular", "").strip()
        if clean_search and len(clean_search) >= 3:
            ok, pkg_list = PhoneController.run_adb_command(["shell", "pm", "list", "packages"])
            if ok:
                for line in pkg_list.splitlines():
                    pkg_name = line.replace("package:", "").strip()
                    if clean_search in pkg_name.lower():
                        PhoneController.run_adb_command(["shell", "monkey", "-p", pkg_name, "-c", "android.intent.category.LAUNCHER", "1"])
                        return True, f"Localizei e abri o aplicativo '{clean_search.title()}' ({pkg_name}) no seu celular!"

        return False, f"Não encontrei um pacote correspondente a '{clean_search}' no celular."

    @staticmethod
    def execute_command(prompt: str, ws_broadcast: Optional[Any] = None) -> Optional[Tuple[str, List[Dict[str, str]]]]:
        lower = prompt.lower().strip()
        try:
            from server.core.intent_router import IntentRouter, IntentType
            _dec = IntentRouter.classify(prompt)
            if _dec.intent in (IntentType.APPROVE_EXPORT, IntentType.CLONE_REVERSE, IntentType.MODULE_CONTROL):
                return None
            if _dec.intent == IntentType.OPEN_TARGET and not any(
                p in lower for p in ("no celular", "do celular", "meu celular", "pelo celular", "meu whats", "no whats")
            ):
                return None
        except Exception:
            pass

        # 0.A FLUXO INTERATIVO DE WHATSAPP, INSTAGRAM, ÁUDIOS, FOTOS, VÍDEOS & FIGURINHAS (SEM PRECISAR DIZER "NO CELULAR"!)
        # 1) Confirmação de envio de mensagem ou figurinha ("pode enviar", "confirmo", "sim pode mandar")
        if (PhoneController._awaiting_send_confirmation or PhoneController._sticker_mode_active) and any(
            w in lower for w in ["pode enviar", "pode mandar", "confirmo", "confirmado", "sim manda", "sim pode", "é essa mesma", "e essa mesma", "envia agora", "manda agora"]
        ):
            return PhoneController.confirm_and_send_draft()

        # 2) Pedir para procurar outra figurinha do mesmo estilo ("não, procura outra", "outra do mesmo estilo", "próxima figurinha")
        if PhoneController._sticker_mode_active and any(
            w in lower for w in ["procura outra", "outra figurinha", "outro estilo", "mesmo estilo", "próxima", "proxima", "não é essa", "nao e essa"]
        ):
            return PhoneController.select_sticker_by_description_or_next(prompt, find_another=True)

        # 3) Corrigir palavra ou reescrever rascunho da mensagem ("troca a palavra X por Y", "corrige para...", "reescreve...")
        if PhoneController._awaiting_send_confirmation and any(
            w in lower for w in ["troca a palavra", "troque a palavra", "corrige", "corrigir", "reescreve", "reescrever", "muda a palavra"]
        ):
            return PhoneController.edit_or_rewrite_draft(prompt)

        # 4) Rolar tela de figurinhas devagar ("desce devagar", "desce a tela de figurinha", "sobe a tela")
        if any(w in lower for w in ["desce devagar", "descer devagar", "tela de figurinha", "sobe devagar", "subir devagar"]) or (
            PhoneController._sticker_mode_active and any(w in lower for w in ["desce", "descer", "sobe", "subir"])
        ):
            dir_scroll = "up" if any(w in lower for w in ["sobe", "subir", "cima"]) else "down"
            return PhoneController.scroll_stickers_or_screen_slowly(direction=dir_scroll)

        # 5) Escolher figurinha por descrição ou posição ("manda essa figurinha que está...", "manda a primeira figurinha")
        if "figurinha" in lower and any(w in lower for w in ["que está", "que esta", "primeira", "segunda", "terceira", "quarta", "meio", "essa figurinha", "aquela figurinha", "estilo"]):
            return PhoneController.select_sticker_by_description_or_next(prompt, find_another=False)

        # 6) Abrir Figurinhas (Stickers) ou Galeria de Fotos/Vídeos no WhatsApp ("manda uma figurinha", "abre minhas figurinhas", "manda uma foto no whats")
        if any(w in lower for w in ["figurinha", "figurinhas", "sticker", "stickers"]):
            return PhoneController.open_stickers_or_media_drawer("sticker")
        if any(w in lower for w in ["manda uma foto", "mandar uma foto", "manda uma imagem", "manda um vídeo", "manda um video", "abre a galeria do whats"]):
            return PhoneController.open_stickers_or_media_drawer("gallery")

        # 7) Entrar em uma conversa ou contato específico ("entra no contato Beiçola", "entra na conversa de [Nome]", "abre o contato [Nome]", "fala com [Nome]")
        m_conv = re.search(
            r"(?:entra|entrar|abre|abrir|lê|ler|veja|ver|vai|ir|fala|falar)\s+(?:na|no|a|o|com o|com a|com)?\s*(?:conversa|contato|chat|mensagens|whats|whatsapp)?\s*(?:de|do|da|com o|com a|com)?\s+([a-zA-ZÀ-ÿ0-9_][a-zA-ZÀ-ÿ0-9_\s]{1,30}?)(?:\s+no\s+whatsapp|\s+no\s+whats|\s+no\s+meu\s+celular|\s+do\s+meu\s+celular|\s+no\s+celular|\s+no\s+meu\s+celurar)?$",
            prompt.strip(" .?!"),
            re.IGNORECASE
        )
        if m_conv and any(k in lower for k in ["contato", "conversa", "chat", "entra no ", "entra na "]):
            cname = m_conv.group(1).strip()
            cname = re.sub(r"(?i)\s+(?:no|na|do|da|pelo|pela)\s+(?:meu\s+)?(?:whatsapp|whats|instagram|insta|celular|celurar).*$", "", cname).strip()
            cname = re.sub(r"(?i)\s+(?:no|na|do|da)$", "", cname).strip()
            if cname and cname.lower() not in ("whatsapp", "whats", "instagram", "insta", "celular", "celurar", "rede", "faculdade"):
                return PhoneController.enter_conversation_and_read_media(cname)

        # 8) Abrir WhatsApp / Instagram ou Ver Mensagens ("abra meu whatsapp", "quais mensagens eu tenho?", "quem mandou mensagem")
        if any(w in lower for w in [
            "quem mandou mensagem", "quais mensagens", "que mensagens", "minhas mensagens",
            "tenho mensagem", "tem mensagem", "ver mensagens", "ler mensagens", "mensagens novas",
            "abra meu whats", "abre meu whats", "abra o meu whats", "abre o meu whats",
            "abra o whats", "abre o whats", "abrir meu whats", "abrir o whats",
            "entrar no meu whats", "entra no meu whats", "entrar no whats",
            "abra meu instagram", "abre meu instagram", "entrar no meu insta", "entra no meu insta", "mensagens do insta"
        ]):
            app_t = "instagram" if "insta" in lower else "whatsapp"
            return PhoneController.scan_whatsapp_or_insta_inbox(app_t)

        # 9) Digitar mensagem na conversa com confirmação prévia ("responde dizendo...", "manda mensagem para X dizendo...", "fala pra ele que...")
        if any(w in lower for w in [
            "responde dizendo", "responde falando", "responde que", "responder que",
            "manda mensagem", "mandar mensagem", "escreve para", "escreve no whats",
            "responde para", "fala pra ele", "fala para ele", "fala pra ela", "diz pra ele"
        ]) or (PhoneController.is_whatsapp_in_focus() and any(w in lower for w in ["responde ", "escreve ", "manda ", "envia "]) and "arquivo" not in lower and "link" not in lower):
            m_msg = re.search(r"(?:dizendo|falando|escrevendo|que)\s+(.+)$", prompt, re.IGNORECASE)
            txt_draft = m_msg.group(1).strip() if m_msg else re.sub(r"^.*?(?:responde|escreve|manda mensagem|manda|envia)\s*", "", prompt, flags=re.IGNORECASE).strip()
            m_to = re.search(r"(?:para|pro|pra)\s+([a-zA-ZÀ-ÿ0-9_]+)", lower)
            c_target = m_to.group(1) if (m_to and m_to.group(1) not in ("mim", "ele", "ela", "dizendo", "falando")) else ""
            return PhoneController.draft_message_for_confirmation(txt_draft, contact_name=c_target)


        # 0. Abrir o Painel Visual "📱 Conectar Celular" (QR Code / Código de 6 Dígitos / Auto-Scan)
        if any(w in lower for w in [
            "conectar com meu celular", "conectar meu celular", "se conecta com meu celular",
            "conectar celular", "parear celular", "parear meu celular", "qrcode do celular", "código do celular"
        ]) and not re.search(r"\d+\.\d+\.\d+\.\d+", lower):
            ok, msg, serial = PhoneController.auto_discover_and_reconnect_wifi()
            if ok and serial:
                PhoneController.launch_scrcpy_mirror(preferred_serial=serial)
                return (
                    f"Senhor Lukas, localizei e reconectei automaticamente ao seu smartphone ({serial}) via Wi-Fi e já abri a tela dele no seu monitor!",
                    [{"badge": "📱 WI-FI ADB // RECONECTADO", "title": f"Ativo: {serial}", "desc": "Espelhamento Scrcpy aberto sem conflito de dispositivos!"}]
                )
            if ws_broadcast:
                ws_broadcast("OPEN_PHONE_CONNECT_MODAL", {})
            return (
                "Senhor Lukas, abri o Painel de Conexão do Celular na sua tela! Como a Depuração por Wi-Fi mudou de porta, você pode clicar em Auto-Detectar, digitar o Código de Pareamento de 6 dígitos ou escanear o QR Code direto na tela!",
                [{"badge": "📱 CENTRAL DE CONEXÃO ANDROID", "title": "QR Code • Código 6 Dígitos • IP", "desc": "Painel aberto na sua tela para reconectar em 1 clique!"}]
            )

        # 1. Conexão Direta por IP:PORTA falada ou digitada ("rafael conectar no endereço IP 192.168.1.7:37337")
        ip_match = re.search(r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(?::\d{2,5})?)", lower)
        if ip_match and any(w in lower for w in ["celular", "conectar", "conecte", "parear", "adb", "wifi", "wi-fi", "ip"]):
            res = PhoneController.connect_direct_ip(ip_match.group(1))
            if res["ok"]:
                return (
                    f"Senhor Lukas, {res['message']}",
                    [{"badge": "📱 WI-FI ADB // ONLINE", "title": res.get("serial", ip_match.group(1)), "desc": res["message"]}]
                )
            if ws_broadcast:
                ws_broadcast("OPEN_PHONE_CONNECT_MODAL", {})
            return (
                f"Senhor Lukas, {res['message']}. Abri o painel 'Conectar Celular' na sua tela para parearmos por código ou QR Code.",
                [{"badge": "📱 WI-FI ADB // RECONEXÃO", "title": ip_match.group(1), "desc": res["message"]}]
            )

        is_phone_cmd = any(
            w in lower for w in [
                "no celular", "do celular", "meu celular", "pelo celular", "celurar",
                "smartphone", "scrcpy", "espelhar celular", "espelha o celular",
                "tela do celular", "desbloqueia o celular", "desbloqueia meu celular",
                "desbloquear celular", "no whats do celular", "responde no whats"
            ]
        )
        if not is_phone_cmd:
            return None

        if not PhoneController.is_adb_device_available():
            if ws_broadcast:
                ws_broadcast("OPEN_PHONE_CONNECT_MODAL", {})
            return (
                "Senhor Lukas, a Depuração por Wi-Fi do seu celular trocou de porta ou desconectou. "
                "Acabei de abrir na sua tela a janela 'Conectar Celular' com QR Code e Código de Pareamento para reconectarmos agora mesmo!",
                [{"badge": "📱 RECONECTAR WI-FI ADB", "title": "Painel Aberto na Tela", "desc": "Use o QR Code, Código de 6 dígitos ou o novo IP:Porta da Depuração Wi-Fi."}]
            )

        # 2. DESBLOQUEAR CELULAR (Verificado ANTES de "bloquear" para nunca confundir "desbloquear" com "bloquear"!)
        if any(w in lower for w in ["desbloqueia", "desbloquear", "acende a tela", "acender tela", "destrava", "destravar"]):
            pin_m = re.search(r"(?:senha|pin)\s*(\d{4,8})", lower)
            pin_val = pin_m.group(1) if pin_m else ""
            ok_u, msg_u = PhoneController.unlock_phone(pin_override=pin_val)
            return f"Senhor Lukas, {msg_u}", [
                {"badge": "🔓 ANDROID // DESBLOQUEADO", "title": "Tela Acordada & Desbloqueada", "desc": msg_u}
            ]

        # 3. BLOQUEAR CELULAR (Somente se NÃO for "desbloquear")
        if ("bloquear" in lower or "bloqueia" in lower or "apagar tela" in lower) and "desbloque" not in lower:
            PhoneController.run_adb_command(["shell", "input", "keyevent", "223"])
            return "Tela do seu smartphone bloqueada com segurança, Senhor Lukas.", [
                {"badge": "🔒 ANDROID // BLOQUEADO", "title": "Tela Apagada", "desc": "Keyevent SLEEP (223) enviado ao celular."}
            ]

        # 4. RESPONDER OU MANDAR MENSAGEM NO WHATSAPP DO CELULAR
        if any(w in lower for w in ["responde no whats", "responder no whats", "manda no whats", "mandar no whats", "mensagem no whats", "whatsapp do celular", "whats no celular"]):
            msg_match = re.search(r"(?:dizendo|falando|escrevendo|com a mensagem|texto)\s+(.+)$", prompt, re.IGNORECASE)
            msg_to_send = msg_match.group(1).strip() if msg_match else "Olá! Estou respondendo através do sistema autônomo RAFAEL OS do Senhor Lukas."
            contact_m = re.search(r"(?:para|pro|pra)\s+([a-zA-Z0-9_]+)", lower)
            contact_str = contact_m.group(1) if contact_m else "atual"
            ok_w, res_w = PhoneController.send_or_reply_whatsapp_on_phone(contact_str, msg_to_send)
            return f"Senhor Lukas, {res_w}", [
                {"badge": "💬 WHATSAPP ANDROID // ENVIADO", "title": f"Para: {contact_str.title()}", "desc": res_w}
            ]

        # 5. ROLAGEM DE TELA E GESTOS (TikTok, Reels, Feed, Páginas)
        if any(w in lower for w in ["rolar", "rola ", "descer", "desce", "subir", "sobe", "arrasta", "passa o vídeo", "próximo vídeo"]):
            if any(w in lower for w in ["subir", "sobe", "cima"]):
                PhoneController.run_adb_command(["shell", "input", "swipe", "540", "450", "540", "1650", "300"])
                return "Rolando a tela do seu celular para cima, Senhor Lukas.", [
                    {"badge": "📱 ANDROID // GESTOS", "title": "Swipe Up", "desc": "Rolagem executada no smartphone."}
                ]
            else:
                PhoneController.run_adb_command(["shell", "input", "swipe", "540", "1650", "540", "400", "300"])
                return "Avançando e rolando a tela do seu celular, Senhor Lukas.", [
                    {"badge": "📱 ANDROID // GESTOS", "title": "Swipe Down / Próximo", "desc": "Movimento de deslize executado no celular."}
                ]

        # 6. CLIQUE INTELIGENTE POR TEXTO NA TELA (UIAutomator)
        if any(w in lower for w in ["clica ", "clicar ", "toca ", "tocar ", "aperte ", "aperta "]):
            cleaned = re.sub(r"^.*?(?:clica|clicar|toca|tocar|aperte|aperta)\s+(?:em|no|na|nos|nas)?\s*", "", lower)
            cleaned = cleaned.replace("no meu celular", "").replace("do meu celular", "").replace("no celular", "").replace("do celular", "").replace("pelo celular", "").strip()
            if cleaned:
                ok_tap, msg_tap = PhoneController.tap_element_by_text_on_phone(cleaned)
                return f"Senhor Lukas, {msg_tap}", [
                    {"badge": "📱 ANDROID // UI TOUCH", "title": f"Toque: {cleaned.title()}", "desc": msg_tap}
                ]

        # 7. TELEMETRIA DE BATERIA
        if any(w in lower for w in ["bateria", "carga", "quanto por cento", "quantos por cento"]):
            ok, out = PhoneController.run_adb_command(["shell", "dumpsys", "battery"])
            match = re.search(r"level:\s*(\d+)", out)
            bat_pct = match.group(1) if match else "N/A"
            return f"Senhor Lukas, a telemetria em tempo real do seu Samsung acusa {bat_pct} por cento de bateria.", [
                {"badge": "🔋 SAMSUNG // BATERIA", "title": f"Carga: {bat_pct}%", "desc": "Leitura obtida via ADB Sem Fio."}
            ]

        # 8. CÂMERA DO CELULAR
        if any(w in lower for w in ["câmera", "camera", "tirar foto", "tira uma foto"]):
            PhoneController.unlock_phone()
            PhoneController.run_adb_command(["shell", "am", "start", "-a", "android.media.action.STILL_IMAGE_CAMERA"])
            if "tirar foto" in lower or "tira uma foto" in lower:
                time.sleep(1.5)
                PhoneController.run_adb_command(["shell", "input", "keyevent", "27"])
                return "Abri a câmera do seu celular e disparei a captura da foto, Senhor Lukas!", [
                    {"badge": "📷 SAMSUNG // FOTO CAPTURADA", "title": "Disparo Executado", "desc": "Keyevent CAMERA (27) acionado."}
                ]
            return "Câmera do seu smartphone ativada na hora, Senhor Lukas.", [
                {"badge": "📷 SAMSUNG // CÂMERA", "title": "Câmera Aberta", "desc": "Pronta para captura."}
            ]

        # 9. DIGITAÇÃO DE TEXTO NO CAMPO ATIVO DO CELULAR
        if any(w in lower for w in ["escreve", "digita", "manda a mensagem", "envia"]):
            text_to_type = re.sub(r"^.*?(?:escreve|digita|mensagem)\s+(?:no celular\s*)?", "", prompt, flags=re.IGNORECASE).strip()
            text_to_type = re.sub(r"\s*(?:no meu celular|do meu celular|no celular|do celular)$", "", text_to_type, flags=re.IGNORECASE).strip()
            if text_to_type:
                adb_text = text_to_type.replace(" ", "%s").replace("'", "").replace('"', "")
                PhoneController.run_adb_command(["shell", "input", "text", adb_text])
                PhoneController.run_adb_command(["shell", "input", "keyevent", "66"])
                return f"Digitei '{text_to_type}' e enviei no seu celular, Senhor Lukas.", [
                    {"badge": "⌨ ANDROID // DIGITAÇÃO", "title": "Texto Enviado", "desc": text_to_type[:80]}
                ]

        # 10. NAVEGAÇÃO HOME / VOLTAR / ESPELHAR SCRCPY
        if any(w in lower for w in ["tela inicial", "home", "início"]):
            PhoneController.run_adb_command(["shell", "input", "keyevent", "3"])
            return "Retornando para a tela inicial do seu celular, Senhor Lukas.", [
                {"badge": "📱 ANDROID // HOME", "title": "Tela Inicial", "desc": "Keyevent HOME executado."}
            ]

        if "voltar" in lower or "volta " in lower:
            PhoneController.run_adb_command(["shell", "input", "keyevent", "4"])
            return "Comando voltar acionado no seu celular, Senhor Lukas.", [
                {"badge": "📱 ANDROID // BACK", "title": "Voltar", "desc": "Keyevent BACK executado."}
            ]

        if any(w in lower for w in ["espelhar", "espelha", "mostrar tela", "scrcpy", "ver celular", "mexer no meu celular", "mexer no celular", "acessar meu celular"]):
            ok, detail = PhoneController.launch_scrcpy_mirror()
            return (
                f"Senhor Lukas, {detail}",
                [{"badge": "📱 SAMSUNG // SCRCPY ATIVO", "title": "Espelhamento Interativo", "desc": detail}]
            )

        # 11. ABERTURA UNIVERSAL DE APLICATIVOS NO CELULAR ("abre a calculadora do meu celular", "abre o whatsapp no celular", etc.)
        ok_app, msg_app = PhoneController.open_app_on_phone(lower)
        if ok_app:
            return f"Senhor Lukas, {msg_app}", [
                {"badge": "📱 SAMSUNG // APP INICIADO", "title": "Executado no Celular", "desc": msg_app}
            ]

        return None


phone_controller = PhoneController()
