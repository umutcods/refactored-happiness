import os
import platform
import subprocess
import sys
import re

class HardwareDetector:
    @staticmethod
    def get_system_specs():
        """
        Detects system CPU cores, CPU name, GPU name, and GPU VRAM (in GB).
        Returns a tuple: (cpu_cores, cpu_name, gpu_name, gpu_vram_gb)
        """
        cpu_cores = os.cpu_count() or 4
        cpu_name = "Unknown CPU"
        gpu_name = "Unknown GPU"
        gpu_vram = None
        
        # 1. Get CPU Name
        if platform.system() == "Windows":
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                    val, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                    cpu_name = str(val).strip()
            except Exception:
                pass
        elif platform.system() == "Darwin":
            try:
                out = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True, stderr=subprocess.DEVNULL, timeout=1.5)
                if out:
                    cpu_name = out.strip()
            except Exception:
                pass
        else: # Linux
            try:
                with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if "model name" in line:
                            cpu_name = line.split(":", 1)[1].strip()
                            break
            except Exception:
                pass

        # 2. Get GPU Name and VRAM
        if platform.system() == "Windows":
            # Registry scan for GPU name and 64-bit VRAM (bypassing WMI 4GB limit)
            try:
                import winreg
                key_path = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as hkey:
                    i = 0
                    gpus = []
                    while True:
                        try:
                            subkey_name = winreg.EnumKey(hkey, i)
                            with winreg.OpenKey(hkey, subkey_name) as subkey:
                                try:
                                    desc, _ = winreg.QueryValueEx(subkey, "DriverDesc")
                                    # Try 64-bit property first
                                    try:
                                        mem, _ = winreg.QueryValueEx(subkey, "HardwareInformation.qwMemorySize")
                                        mem_bytes = int.from_bytes(mem, byteorder="little") if isinstance(mem, bytes) else int(mem)
                                    except Exception:
                                        # Fallback to 32-bit property
                                        mem, _ = winreg.QueryValueEx(subkey, "HardwareInformation.MemorySize")
                                        mem_bytes = int.from_bytes(mem, byteorder="little") if isinstance(mem, bytes) else int(mem)
                                    
                                    gpus.append((desc, mem_bytes / (1024**3)))
                                except Exception:
                                    pass
                            i += 1
                        except OSError:
                            break
                    if gpus:
                        # Select the GPU with largest VRAM (typically the dedicated one in hybrid graphics setups)
                        gpus.sort(key=lambda x: x[1], reverse=True)
                        gpu_name, gpu_vram = gpus[0]
            except Exception:
                pass

            # Fallback to legacy WMI/PowerShell if registry method failed to find VRAM
            if gpu_vram is None:
                try:
                    cmd = 'powershell -NoProfile -Command "Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM"'
                    out = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL, timeout=1.5)
                    gpus = []
                    for line in out.strip().splitlines():
                        line_clean = line.strip()
                        if not line_clean or line_clean.startswith("Name") or line_clean.startswith("----"):
                            continue
                        m = re.match(r"^(.*?)\s+(\d+)$", line_clean)
                        if m:
                            name_str = m.group(1).strip()
                            ram_bytes = int(m.group(2))
                            gpus.append((name_str, ram_bytes / (1024**3)))
                    if gpus:
                        gpus.sort(key=lambda x: x[1], reverse=True)
                        gpu_name, gpu_vram = gpus[0]
                except Exception:
                    pass

        elif platform.system() == "Darwin":
            try:
                out = subprocess.check_output("system_profiler SPDisplaysDataType", shell=True, text=True, stderr=subprocess.DEVNULL, timeout=1.5)
                chipset_m = re.search(r"Chipset Model:\s*(.*)", out, re.IGNORECASE)
                if chipset_m:
                    gpu_name = chipset_m.group(1).strip()
                vram_m = re.search(r"VRAM \(Total\):\s*(\d+)\s*(MB|GB)", out, re.IGNORECASE)
                if vram_m:
                    val = int(vram_m.group(1))
                    unit = vram_m.group(2).upper()
                    gpu_vram = val / 1024.0 if unit == "MB" else val
            except Exception:
                pass
        else: # Linux
            try:
                out_name = subprocess.check_output("lspci | grep -i vga", shell=True, text=True, stderr=subprocess.DEVNULL, timeout=1.5)
                if out_name:
                    parts = out_name.strip().split(":", 2)
                    if len(parts) > 2:
                        gpu_name = parts[2].strip()
                    else:
                        gpu_name = out_name.strip()
                
                out = subprocess.check_output("lspci -v -s $(lspci | grep VGA | cut -d' ' -f 1) | grep prefetchable", shell=True, text=True, stderr=subprocess.DEVNULL, timeout=1.5)
                m = re.findall(r"size=(\d+)([MG])", out, re.IGNORECASE)
                if m:
                    vram_mb = 0
                    for val, unit in m:
                        val = int(val)
                        if unit.upper() == 'G':
                            vram_mb += val * 1024
                        else:
                            vram_mb += val
                    gpu_vram = vram_mb / 1024.0
            except Exception:
                pass

        if gpu_vram is None:
            gpu_vram = 4.0
            
        return cpu_cores, cpu_name, gpu_name, gpu_vram
