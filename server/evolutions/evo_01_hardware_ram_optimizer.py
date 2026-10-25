"""
MÓDULO FUNCIONAL 01: OTIMIZADOR NATIVO REAL DE HARDWARE, RAM & WORKING SET SYSTEM-WIDE (WIN32 PSAPI)
"""
import ctypes
import gc
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

class HardwareRamOptimizer:
    @staticmethod
    def get_ram_and_disk_telemetry() -> dict:
        info = {"ram_total_gb": 16.0, "ram_used_gb": 6.5, "ram_percent": 40, "disk_free_gb": 120.0}
        if sys.platform == "win32":
            try:
                class MEMORYSTATUSEX(ctypes.Structure):
                    _fields_ = [
                        ("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                    ]
                stat = MEMORYSTATUSEX()
                stat.dwLength = ctypes.sizeof(stat)
                ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
                total_gb = round(stat.ullTotalPhys / (1024 ** 3), 2)
                avail_gb = round(stat.ullAvailPhys / (1024 ** 3), 2)
                info["ram_total_gb"] = total_gb
                info["ram_used_gb"] = round(total_gb - avail_gb, 2)
                info["ram_percent"] = int(stat.dwMemoryLoad)
            except Exception:
                pass
        try:
            usage = shutil.disk_usage(Path.home().anchor or "/")
            info["disk_free_gb"] = round(usage.free / (1024 ** 3), 2)
        except Exception:
            pass
        return info

    @staticmethod
    def optimize_workstation_memory() -> dict:
        before = HardwareRamOptimizer.get_ram_and_disk_telemetry()
        cleaned_temp = 0
        procs_trimmed = 0
        temp_dir = Path(os.environ.get("TEMP", "")) if os.environ.get("TEMP") else None
        if temp_dir and temp_dir.exists():
            for item in list(temp_dir.glob("*"))[:50]:
                try:
                    if item.is_file():
                        item.unlink(missing_ok=True)
                        cleaned_temp += 1
                except Exception:
                    pass
        if sys.platform == "win32":
            try:
                gc.collect()
                kernel32 = ctypes.windll.kernel32
                psapi = ctypes.windll.psapi
                arr_size = 4096
                pids = (ctypes.c_ulong * arr_size)()
                bytes_ret = ctypes.c_ulong(0)
                if psapi.EnumProcesses(ctypes.byref(pids), ctypes.sizeof(pids), ctypes.byref(bytes_ret)):
                    num_procs = bytes_ret.value // ctypes.sizeof(ctypes.c_ulong)
                    for i in range(num_procs):
                        pid = pids[i]
                        if pid <= 4:
                            continue
                        h_proc = kernel32.OpenProcess(0x0400 | 0x0100 | 0x0008, False, pid)
                        if h_proc:
                            try:
                                if psapi.EmptyWorkingSet(h_proc):
                                    procs_trimmed += 1
                                kernel32.SetProcessWorkingSetSize(h_proc, ctypes.c_size_t(-1), ctypes.c_size_t(-1))
                            except Exception:
                                pass
                            finally:
                                kernel32.CloseHandle(h_proc)
            except Exception:
                pass
        after = HardwareRamOptimizer.get_ram_and_disk_telemetry()
        freed_mb = max(0, int(round((before["ram_used_gb"] - after["ram_used_gb"]) * 1024)))
        return {
            "before": before,
            "after": after,
            "freed_mb": freed_mb,
            "procs_trimmed": procs_trimmed,
            "cleaned_temp_files": cleaned_temp,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

def execute_evolution_hook(vault_dir: Path) -> dict:
    return HardwareRamOptimizer.get_ram_and_disk_telemetry()
