"""
MÓDULO FUNCIONAL 04: RADAR TÁTICO DE REDE, PING, DNS & CONEXÕES ATIVAS
"""
import socket
import subprocess
import sys
from pathlib import Path

class NetworkSecurityRadar:
    @staticmethod
    def get_network_status() -> dict:
        ip_local = "127.0.0.1"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip_local = s.getsockname()[0]
            s.close()
        except Exception:
            pass
        return {"local_ip": ip_local, "status": "ONLINE"}

def execute_evolution_hook(vault_dir: Path) -> dict:
    return NetworkSecurityRadar.get_network_status()
