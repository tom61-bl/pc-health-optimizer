#!/usr/bin/env python3
"""
PC Health & Performance Optimizer — 100% Read-Only System Scanner.

Pure Python standard library (zero third-party dependencies).
Supports Windows (consolidated PowerShell/CIM), macOS (sysctl/vm_stat/pmset),
and Linux (/proc + /sys) with parallel scandir storage profiling and
machine-enforced Green/Yellow/Red safety guardrails.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import datetime
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

# Machine-enforced Red-zone path fragments (case-insensitive substring / segment match).
# Any path matching these patterns is strictly forbidden from being classified as Green.
PROTECTED_PATH_PATTERNS: tuple[str, ...] = (
    "c:\\windows",
    "program files",
    "programdata",
    "system volume information",
    "pagefile.sys",
    "/system/",
    "/usr/",
    "/bin/",
    "/sbin/",
    "xwechat_files",
    "wechat files",
    "tencent files",
    "group containers",
    ".ssh",
    ".gnupg",
    ".claude",
    ".gemini",
    ".codex",
    ".lark-cli",
    ".git",
    "obsidian",
    "keychains",
    "appdata\\roaming\\npm",
    "appdata/roaming/npm",
)

CACHE_ENV_VARS: tuple[str, ...] = (
    "PIP_CACHE_DIR",
    "UV_CACHE_DIR",
    "npm_config_cache",
    "HF_HOME",
    "OLLAMA_MODELS",
)

RAM_TYPE_MAP: dict[int, str] = {
    24: "DDR3",
    26: "DDR4",
    30: "LPDDR4",
    34: "DDR5",
    35: "LPDDR5",
}


def normalize_list(value: Any) -> list[Any]:
    """Normalize PowerShell ConvertTo-Json output where single-element arrays collapse to dicts/scalars."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def is_protected_path(path_str: str) -> bool:
    """Return True if path_str falls inside any Red-zone protected asset pattern."""
    if not path_str:
        return False
    norm = path_str.replace("/", "\\").lower().strip()
    norm_unix = path_str.replace("\\", "/").lower().strip()
    for pat in PROTECTED_PATH_PATTERNS:
        pat_l = pat.lower()
        if pat_l in norm or pat_l in norm_unix:
            return True
    return False


def parse_windows_driver_date(raw: Any) -> str:
    """Parse WMI /Date(ms)/ or ISO driver date string into YYYY-MM-DD."""
    s = str(raw or "").strip()
    if not s:
        return ""
    m = re.search(r"/Date\((\d+)\)/", s)
    if m:
        dt = datetime.datetime.fromtimestamp(int(m.group(1)) / 1000, tz=datetime.timezone.utc)
        return dt.strftime("%Y-%m-%d")
    m_iso = re.match(r"(\d{4}-\d{2}-\d{2})", s)
    if m_iso:
        return m_iso.group(1)
    return s


def parse_battery_design_capacity(report_html: str) -> int | None:
    """Extract Design Capacity (mWh) from Windows powercfg /batteryreport HTML."""
    m = re.search(r"DESIGN CAPACITY.*?([\d,]+)\s*mWh", report_html, re.S | re.I)
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return None


def parse_macos_vm_stat(vm_stat_text: str, total_ram_bytes: int) -> dict[str, Any]:
    """Parse macOS `vm_stat` output into memory usage metrics."""
    page_size = 4096
    m_ps = re.search(r"page size of (\d+) bytes", vm_stat_text)
    if m_ps:
        page_size = int(m_ps.group(1))

    def _pages(label: str) -> int:
        m = re.search(rf"{re.escape(label)}:\s+(\d+)\.", vm_stat_text)
        return int(m.group(1)) if m else 0

    free_pages = _pages("Pages free") + _pages("Pages speculative") + _pages("Pages purgeable")
    total_gb = round(total_ram_bytes / (1024**3), 2) if total_ram_bytes > 0 else 0.0
    free_gb = round((free_pages * page_size) / (1024**3), 2)
    used_gb = round(max(0.0, total_gb - free_gb), 2)
    used_pct = round((used_gb / total_gb) * 100, 1) if total_gb > 0 else 0.0
    return {
        "total_gb": total_gb,
        "free_gb": free_gb,
        "used_gb": used_gb,
        "used_pct": used_pct,
        "top_processes": [],
    }


def parse_linux_meminfo(meminfo_text: str) -> dict[str, Any]:
    """Parse Linux `/proc/meminfo` into memory usage metrics."""
    values: dict[str, int] = {}
    for line in meminfo_text.splitlines():
        m = re.match(r"^(\w+):\s+(\d+)\s*kB", line)
        if m:
            values[m.group(1)] = int(m.group(2))
    total_kb = values.get("MemTotal", 0)
    avail_kb = values.get("MemAvailable", values.get("MemFree", 0))
    total_gb = round(total_kb / (1024**2), 2) if total_kb else 0.0
    free_gb = round(avail_kb / (1024**2), 2) if avail_kb else 0.0
    used_gb = round(max(0.0, total_gb - free_gb), 2)
    used_pct = round((used_gb / total_gb) * 100, 1) if total_gb > 0 else 0.0
    return {
        "total_gb": total_gb,
        "free_gb": free_gb,
        "used_gb": used_gb,
        "used_pct": used_pct,
        "top_processes": [],
    }


def run_cmd(cmd: list[str], timeout: int = 20) -> str:
    """Run a read-only command and return stdout safely."""
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        return res.stdout.strip()
    except Exception:
        return ""


def run_ps_json(script: str, timeout: int = 35) -> Any:
    """Run a read-only PowerShell script returning JSON via UTF-16LE EncodedCommand."""
    full_script = (
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n"
        "$ErrorActionPreference='SilentlyContinue'\n"
        "& {\n" + script + "\n} | ConvertTo-Json -Depth 4 -Compress"
    )
    encoded = base64.b64encode(full_script.encode("utf-16-le")).decode("ascii")
    out = run_cmd(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
        timeout=timeout,
    )
    if not out:
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return None


def safe_dir_size_gb(path: Path, max_files: int = 40000, max_seconds: float = 2.5) -> float:
    """
    Fast iterative directory size measurement using os.scandir().
    Avoids extra stat() syscalls on Windows and enforces strict file & time caps.
    """
    if not path.exists() or not path.is_dir():
        return 0.0
    total = 0
    count = 0
    deadline = time.monotonic() + max_seconds
    stack = [str(path)]
    while stack:
        current = stack.pop()
        if time.monotonic() > deadline:
            break
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        else:
                            total += entry.stat(follow_symlinks=False).st_size
                            count += 1
                            if count >= max_files:
                                return round(total / (1024**3), 2)
                    except OSError:
                        continue
        except OSError:
            continue
    return round(total / (1024**3), 2)


def _measure_hogs(
    candidates: list[tuple[str, Path, str]],
    fast: bool = False,
) -> list[dict[str, Any]]:
    """Measure candidate cache/storage directories in parallel using ThreadPoolExecutor."""
    if fast:
        return []
    existing = [
        (label, p, tier) for label, p, tier in candidates if p.exists() and not is_protected_path(str(p))
    ]
    if not existing:
        return []

    hogs: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=min(6, len(existing))) as pool:
        future_map = {pool.submit(safe_dir_size_gb, p): (label, p, tier) for label, p, tier in existing}
        for fut in as_completed(future_map):
            label, p, tier = future_map[fut]
            try:
                gb = fut.result()
            except Exception:
                gb = 0.0
            if gb >= 0.05:
                hogs.append({"name": label, "path": str(p), "size_gb": gb, "tier": tier})

    hogs.sort(key=lambda x: x["size_gb"], reverse=True)
    return hogs[:8]


def _read_windows_battery_design_mwh() -> int | None:
    """Run read-only `powercfg /batteryreport` to extract battery Design Capacity in mWh."""
    tmp_bat = Path(tempfile.gettempdir()) / f"pc_health_bat_{os.getpid()}.html"
    try:
        subprocess.run(
            ["powercfg", "/batteryreport", "/output", str(tmp_bat)],
            capture_output=True,
            timeout=15,
        )
        if tmp_bat.exists():
            txt = tmp_bat.read_text(encoding="utf-8", errors="ignore")
            return parse_battery_design_capacity(txt)
    except Exception:
        return None
    finally:
        with contextlib.suppress(OSError):
            tmp_bat.unlink(missing_ok=True)
    return None


WINDOWS_CONSOLIDATED_PS = r"""
$cs = Get-CimInstance Win32_ComputerSystem
$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$bios = Get-CimInstance Win32_BIOS
$ram = @(Get-CimInstance Win32_PhysicalMemory | Select-Object Capacity, Speed, PartNumber, DeviceLocator, SMBIOSMemoryType)
$gpus = @(Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM, DriverVersion, DriverDate, CurrentHorizontalResolution, CurrentVerticalResolution, CurrentRefreshRate, Status)
$procs = @(Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 8 Name, @{N='RAM_MB';E={[math]::Round($_.WorkingSet64/1MB,1)}})
$vols = @(Get-Volume | Where-Object { $_.DriveLetter } | Select-Object DriveLetter, FileSystemLabel, @{N='Free_GB';E={[math]::Round($_.SizeRemaining/1GB,2)}}, @{N='Total_GB';E={[math]::Round($_.Size/1GB,2)}}, HealthStatus)
$disks = @(Get-PhysicalDisk | Select-Object FriendlyName, MediaType, BusType, HealthStatus, @{N='Size_GB';E={[math]::Round($_.Size/1GB,0)}})

$b = Get-CimInstance Win32_Battery | Select-Object -First 1
$full = Get-CimInstance -Namespace root\wmi -ClassName BatteryFullChargedCapacity | Select-Object -First 1
$st = Get-CimInstance -Namespace root\wmi -ClassName BatteryStatus | Select-Object -First 1

$edid = Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorID | Select-Object -First 1
$panel = if ($edid) { ($edid.UserFriendlyName | Where-Object { $_ -ne 0 } | ForEach-Object { [char]$_ }) -join '' } else { '' }
$dpi = (Get-ItemProperty "HKCU:\Control Panel\Desktop\WindowMetrics" -Name AppliedDPI).AppliedDPI
$icm = (Get-ChildItem "HKCU:\Software\Microsoft\Windows NT\CurrentVersion\ICM\ProfileAssociations\Display" -Recurse | ForEach-Object { (Get-ItemProperty $_.PSPath).ICMProfile } | Where-Object { $_ } | Select-Object -First 1)
$acmRow = Get-ChildItem "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\MonitorDataStore" | ForEach-Object { Get-ItemProperty $_.PSPath } | Where-Object { $_.AutoColorManagementSupported -eq 1 } | Select-Object -First 1
$hvci = (Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity").Enabled
$mp = Get-MpComputerStatus | Select-Object RealTimeProtectionEnabled, AMRunningMode, IsTamperProtected

$saUser = Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
$runUser = Get-ItemProperty "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$enabledStartup = @()
if ($runUser) {
    foreach ($p in $runUser.PSObject.Properties) {
        if ($p.Name -match '^PS') { continue }
        $bytes = if ($saUser) { $saUser.($p.Name) } else { $null }
        $isDisabled = ($bytes -and $bytes[0] -eq 3)
        if (-not $isDisabled) { $enabledStartup += $p.Name }
    }
}

[PSCustomObject]@{
    Manufacturer = $cs.Manufacturer
    Model = $cs.Model
    BIOS = $bios.SMBIOSBIOSVersion
    OSCaption = $os.Caption
    OSBuild = $os.BuildNumber
    TotalRAM_GB = [math]::Round($os.TotalVisibleMemorySize / 1MB, 2)
    FreeRAM_GB = [math]::Round($os.FreePhysicalMemory / 1MB, 2)
    CPUName = if ($cpu.Name) { $cpu.Name.Trim() } else { "" }
    CPUCores = $cpu.NumberOfCores
    CPUThreads = $cpu.NumberOfLogicalProcessors
    Virtualization = $cpu.VirtualizationFirmwareEnabled
    RAMModules = $ram
    GPUs = $gpus
    TopProcesses = $procs
    Volumes = $vols
    PhysicalDisks = $disks
    BatteryName = $b.Name
    BatteryChargePct = $b.EstimatedChargeRemaining
    BatteryFullCharge_mWh = $full.FullChargedCapacity
    BatteryPowerOnline = $st.PowerOnline
    Panel = $panel
    DPI = $dpi
    ICC = if ($icm -is [array]) { $icm[0] } else { "$icm" }
    ACMSupported = if ($acmRow) { [bool]$acmRow.AutoColorManagementSupported } else { $false }
    ACMEnabled = if ($acmRow) { [bool]$acmRow.AutoColorManagementEnabled } else { $false }
    HVCIEnabled = ($hvci -eq 1)
    DefenderMode = $mp.AMRunningMode
    DefenderRealTime = $mp.RealTimeProtectionEnabled
    EnabledStartup = $enabledStartup
}
"""


def parse_windows_telemetry(
    raw: dict[str, Any] | None,
    design_mwh: int | None = None,
) -> dict[str, Any]:
    """Transform consolidated Windows PowerShell JSON into normalized scan schema."""
    data: dict[str, Any] = {
        "meta": {
            "os_family": "Windows",
            "scanned_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "hostname": platform.node(),
        },
        "hardware": {},
        "memory": {"total_gb": 0.0, "free_gb": 0.0, "used_gb": 0.0, "used_pct": 0.0, "top_processes": []},
        "drives": [],
        "battery": {"present": False},
        "display": {},
        "security": {},
        "startup_enabled": [],
        "caches": {var: os.environ.get(var, "") for var in CACHE_ENV_VARS},
        "top_storage_hogs": [],
    }
    if not raw:
        return data

    total_ram = float(raw.get("TotalRAM_GB") or 0)
    free_ram = float(raw.get("FreeRAM_GB") or 0)
    used_gb = round(max(0.0, total_ram - free_ram), 2)
    used_pct = round((used_gb / total_ram) * 100, 1) if total_ram > 0 else 0.0

    ram_mods = normalize_list(raw.get("RAMModules"))
    ram_speed = ram_mods[0].get("Speed") if ram_mods and isinstance(ram_mods[0], dict) else None
    ram_type_code = (
        ram_mods[0].get("SMBIOSMemoryType") if ram_mods and isinstance(ram_mods[0], dict) else None
    )
    ram_type = RAM_TYPE_MAP.get(ram_type_code, "LPDDR/DDR")
    soldered = ram_type.startswith("LP") or len(ram_mods) >= 4

    gpus = [g for g in normalize_list(raw.get("GPUs")) if isinstance(g, dict)]
    primary_gpu = next((g for g in gpus if g.get("CurrentHorizontalResolution")), gpus[0] if gpus else {})
    drv_date = parse_windows_driver_date(primary_gpu.get("DriverDate"))

    disks = [d for d in normalize_list(raw.get("PhysicalDisks")) if isinstance(d, dict)]
    primary_disk = disks[0] if disks else {}

    soldered_note = ", Soldered" if soldered else ""
    data["hardware"] = {
        "manufacturer": raw.get("Manufacturer") or "",
        "model": raw.get("Model") or "Windows PC",
        "bios": raw.get("BIOS") or "",
        "os": f"{raw.get('OSCaption') or 'Windows'} (Build {raw.get('OSBuild') or ''})",
        "cpu": raw.get("CPUName") or "",
        "cpu_cores": int(raw.get("CPUCores") or 0),
        "cpu_threads": int(raw.get("CPUThreads") or 0),
        "virtualization": bool(raw.get("Virtualization", False)),
        "ram_total_gb": total_ram,
        "ram_spec": f"{int(round(total_ram))}GB {ram_type}-{ram_speed or '?'} ({len(ram_mods)}ch{soldered_note})",
        "ram_soldered": soldered,
        "gpu_name": primary_gpu.get("Name") or "Unknown GPU",
        "gpu_driver_version": primary_gpu.get("DriverVersion") or "",
        "gpu_driver_date": drv_date,
        "gpu_all": [str(g.get("Name") or "") for g in gpus],
        "disk_model": (
            f"{primary_disk.get('FriendlyName') or 'NVMe SSD'} "
            f"({primary_disk.get('Size_GB') or '?'}GB {primary_disk.get('BusType') or ''})".strip()
        ),
        "disk_health": primary_disk.get("HealthStatus") or "Unknown",
    }

    data["memory"] = {
        "total_gb": total_ram,
        "free_gb": free_ram,
        "used_gb": used_gb,
        "used_pct": used_pct,
        "top_processes": [p for p in normalize_list(raw.get("TopProcesses")) if isinstance(p, dict)],
    }

    for v in normalize_list(raw.get("Volumes")):
        if not isinstance(v, dict):
            continue
        t_gb = float(v.get("Total_GB") or 0)
        f_gb = float(v.get("Free_GB") or 0)
        f_pct = round((f_gb / t_gb) * 100, 1) if t_gb > 0 else 0.0
        data["drives"].append(
            {
                "letter": f"{v.get('DriveLetter', '')}:",
                "label": v.get("FileSystemLabel") or "",
                "total_gb": t_gb,
                "free_gb": f_gb,
                "used_gb": round(max(0.0, t_gb - f_gb), 2),
                "free_pct": f_pct,
                "health": v.get("HealthStatus") or "Healthy",
            }
        )

    if raw.get("BatteryFullCharge_mWh"):
        full_mwh = int(raw["BatteryFullCharge_mWh"])
        health_pct = round((full_mwh / design_mwh) * 100, 2) if design_mwh else None
        data["battery"] = {
            "present": True,
            "name": raw.get("BatteryName") or "",
            "design_mwh": design_mwh,
            "full_charge_mwh": full_mwh,
            "health_pct": health_pct,
            "charge_pct": raw.get("BatteryChargePct"),
            "plugged_in": bool(raw.get("BatteryPowerOnline")),
        }

    res_w = primary_gpu.get("CurrentHorizontalResolution") or ""
    res_h = primary_gpu.get("CurrentVerticalResolution") or ""
    gpu_res = f"{res_w}x{res_h}" if res_w and res_h else ""
    scale_pct = int(round((int(raw.get("DPI") or 96) / 96) * 100))
    data["display"] = {
        "panel": raw.get("Panel") or "",
        "resolution": gpu_res,
        "refresh_hz": primary_gpu.get("CurrentRefreshRate") or "",
        "scale_pct": scale_pct,
        "icc_profile": raw.get("ICC") or "",
        "acm_supported": bool(raw.get("ACMSupported")),
        "acm_enabled": bool(raw.get("ACMEnabled")),
    }
    data["security"] = {
        "hvci_enabled": bool(raw.get("HVCIEnabled")),
        "defender_mode": raw.get("DefenderMode") or "",
        "defender_realtime": bool(raw.get("DefenderRealTime")),
    }
    data["startup_enabled"] = [str(s) for s in normalize_list(raw.get("EnabledStartup")) if s]
    return data


def scan_windows(fast: bool = False) -> dict[str, Any]:
    """Run consolidated PowerShell telemetry, battery report, and parallel storage scan concurrently."""
    user_home = Path.home()
    candidates: list[tuple[str, Path, str]] = [
        ("Windows Temp Directory", user_home / "AppData/Local/Temp", "green"),
        ("AMD Driver Extraction (C:\\AMD)", Path("C:/AMD"), "green"),
        ("NVIDIA Driver Extraction (C:\\NVIDIA)", Path("C:/NVIDIA"), "green"),
        ("pip / uv Local Cache", user_home / "AppData/Local/pip", "green"),
        ("Chrome User Data", user_home / "AppData/Local/Google/Chrome", "yellow"),
        ("Edge User Data", user_home / "AppData/Local/Microsoft/Edge", "yellow"),
        ("Spotify Offline Cache", user_home / "AppData/Local/Spotify", "yellow"),
        ("Discord Cache", user_home / "AppData/Roaming/discord/Cache", "green"),
        ("VS Code CachedData", user_home / "AppData/Roaming/Code/CachedData", "green"),
    ]

    with ThreadPoolExecutor(max_workers=3) as pool:
        f_ps = pool.submit(run_ps_json, WINDOWS_CONSOLIDATED_PS, 35)
        f_bat = pool.submit(_read_windows_battery_design_mwh) if not fast else None
        f_hogs = pool.submit(_measure_hogs, candidates, fast)

        raw = f_ps.result()
        design_mwh = f_bat.result() if f_bat is not None else None
        hogs = f_hogs.result()

    data = parse_windows_telemetry(raw, design_mwh=design_mwh)
    data["top_storage_hogs"] = hogs
    return data


def scan_macos(fast: bool = False) -> dict[str, Any]:
    """Read-only macOS telemetry via sysctl, vm_stat, pmset, and parallel scandir."""
    total_disk, used_disk, free_disk = shutil.disk_usage("/")
    cpu_brand = (
        run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"]) or platform.processor() or platform.machine()
    )
    cores_str = run_cmd(["sysctl", "-n", "hw.physicalcpu"])
    threads_str = run_cmd(["sysctl", "-n", "hw.logicalcpu"])
    mem_bytes_str = run_cmd(["sysctl", "-n", "hw.memsize"])
    model_id = run_cmd(["sysctl", "-n", "hw.model"]) or f"{platform.machine()} Mac"
    vm_out = run_cmd(["vm_stat"])
    pmset_out = run_cmd(["pmset", "-g", "batt"])

    mem_bytes = int(mem_bytes_str) if mem_bytes_str.isdigit() else 0
    memory = parse_macos_vm_stat(vm_out, mem_bytes)
    is_apple_silicon = platform.machine().lower() in ("arm64", "aarch64")

    battery: dict[str, Any] = {"present": False}
    m_batt = re.search(r"(\d+)%;\s*([^;]+);", pmset_out)
    if m_batt:
        battery = {
            "present": True,
            "name": "Apple Internal Battery",
            "design_mwh": None,
            "full_charge_mwh": None,
            "health_pct": None,
            "charge_pct": int(m_batt.group(1)),
            "plugged_in": "ac power" in pmset_out.lower() or "charging" in m_batt.group(2).lower(),
        }

    home = Path.home()
    candidates: list[tuple[str, Path, str]] = [
        ("User Library Caches", home / "Library/Caches", "yellow"),
        ("Homebrew Cache", home / "Library/Caches/Homebrew", "green"),
        ("Xcode DerivedData", home / "Library/Developer/Xcode/DerivedData", "green"),
        ("Python / UV Cache (~/.cache)", home / ".cache", "green"),
    ]

    return {
        "meta": {
            "os_family": "macOS",
            "scanned_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "hostname": platform.node(),
        },
        "hardware": {
            "manufacturer": "Apple",
            "model": model_id,
            "bios": "",
            "os": f"macOS {platform.mac_ver()[0]}",
            "cpu": cpu_brand,
            "cpu_cores": int(cores_str) if cores_str.isdigit() else (os.cpu_count() or 0),
            "cpu_threads": int(threads_str) if threads_str.isdigit() else (os.cpu_count() or 0),
            "virtualization": True,
            "ram_total_gb": memory["total_gb"],
            "ram_spec": (
                f"{int(round(memory['total_gb']))}GB Unified Memory (Soldered)"
                if is_apple_silicon and memory["total_gb"] > 0
                else f"{int(round(memory['total_gb']))}GB RAM"
            ),
            "ram_soldered": is_apple_silicon,
            "gpu_name": "Apple Silicon Integrated GPU" if is_apple_silicon else "macOS GPU",
            "gpu_driver_version": "Apple Built-in",
            "gpu_driver_date": "",
            "gpu_all": [],
            "disk_model": "Apple Fabric NVMe SSD",
            "disk_health": "Healthy",
        },
        "memory": memory,
        "drives": [
            {
                "letter": "/",
                "label": "Macintosh HD",
                "total_gb": round(total_disk / (1024**3), 1),
                "free_gb": round(free_disk / (1024**3), 1),
                "used_gb": round(used_disk / (1024**3), 1),
                "free_pct": round((free_disk / total_disk) * 100, 1) if total_disk else 0.0,
                "health": "Healthy",
            }
        ],
        "battery": battery,
        "display": {},
        "security": {},
        "startup_enabled": [],
        "caches": {var: os.environ.get(var, "") for var in CACHE_ENV_VARS},
        "top_storage_hogs": _measure_hogs(candidates, fast=fast),
    }


def scan_linux(fast: bool = False) -> dict[str, Any]:
    """Read-only Linux telemetry via /proc, /sys, and shutil.disk_usage."""
    total_disk, used_disk, free_disk = shutil.disk_usage("/")
    meminfo_path = Path("/proc/meminfo")
    memory = (
        parse_linux_meminfo(meminfo_path.read_text(encoding="utf-8", errors="ignore"))
        if meminfo_path.exists()
        else {"total_gb": 0.0, "free_gb": 0.0, "used_gb": 0.0, "used_pct": 0.0, "top_processes": []}
    )

    cpu_model = platform.processor() or platform.machine()
    cpuinfo_path = Path("/proc/cpuinfo")
    if cpuinfo_path.exists():
        for line in cpuinfo_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.lower().startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break

    home = Path.home()
    candidates: list[tuple[str, Path, str]] = [
        ("User Cache (~/.cache)", home / ".cache", "green"),
        ("System Temp (/tmp)", Path("/tmp"), "green"),
    ]

    return {
        "meta": {
            "os_family": "Linux",
            "scanned_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "hostname": platform.node(),
        },
        "hardware": {
            "manufacturer": "Linux",
            "model": f"Linux Workstation ({platform.machine()})",
            "bios": "",
            "os": f"Linux {platform.release()}",
            "cpu": cpu_model,
            "cpu_cores": os.cpu_count() or 0,
            "cpu_threads": os.cpu_count() or 0,
            "virtualization": True,
            "ram_total_gb": memory["total_gb"],
            "ram_spec": f"{int(round(memory['total_gb']))}GB RAM",
            "ram_soldered": False,
            "gpu_name": "Linux Display Adapter",
            "gpu_driver_version": "Kernel",
            "gpu_driver_date": "",
            "gpu_all": [],
            "disk_model": "Root Volume",
            "disk_health": "Healthy",
        },
        "memory": memory,
        "drives": [
            {
                "letter": "/",
                "label": "root",
                "total_gb": round(total_disk / (1024**3), 1),
                "free_gb": round(free_disk / (1024**3), 1),
                "used_gb": round(used_disk / (1024**3), 1),
                "free_pct": round((free_disk / total_disk) * 100, 1) if total_disk else 0.0,
                "health": "Healthy",
            }
        ],
        "battery": {"present": False},
        "display": {},
        "security": {},
        "startup_enabled": [],
        "caches": {var: os.environ.get(var, "") for var in CACHE_ENV_VARS},
        "top_storage_hogs": _measure_hogs(candidates, fast=fast),
    }


def enrich_diagnosis(data: dict[str, Any]) -> dict[str, Any]:
    """
    Compute transparent 100-point health score, hardware strengths vs. ceilings,
    and machine-guarded Green / Yellow / Red optimization items.
    """
    hw = data.get("hardware", {})
    mem = data.get("memory", {})
    drives = data.get("drives", [])
    bat = data.get("battery", {})
    disp = data.get("display", {})
    sec = data.get("security", {})
    startup = data.get("startup_enabled", [])
    caches = data.get("caches", {})
    os_family = data.get("meta", {}).get("os_family", "Windows")

    sys_drive = next(
        (d for d in drives if str(d.get("letter", "")).upper().startswith("C")), drives[0] if drives else None
    )

    pros: list[str] = []
    cons: list[str] = []

    if (hw.get("cpu_cores") or 0) >= 8:
        pros.append(
            f"Strong multi-core CPU: {hw.get('cpu')} ({hw.get('cpu_cores')}C/{hw.get('cpu_threads')}T) — ample headroom for parallel AI agents and builds."
        )
    if hw.get("ram_soldered") and 0 < (hw.get("ram_total_gb") or 0) <= 16.5:
        cons.append(
            f"Physical RAM ceiling: {hw.get('ram_spec')} cannot be upgraded; pair cloud LLM APIs with lightweight local execution instead of 7B+ local models."
        )
    gpu_name = str(hw.get("gpu_name", ""))
    if "Radeon" in gpu_name and "RX" not in gpu_name:
        pros.append(
            f"Efficient integrated GPU: {gpu_name} handles browser hardware acceleration and video decode smoothly."
        )
        cons.append(
            "No discrete GPU: shared system memory limits local deep-learning training or heavy local LLMs."
        )
    if disp.get("resolution") and any(k in str(disp["resolution"]) for k in ("3200", "2880", "3840", "2560")):
        pros.append(
            f"High-DPI display: {disp.get('panel') or 'Built-in panel'} ({disp.get('resolution')} @ {disp.get('refresh_hz') or 60}Hz, {disp.get('scale_pct') or 100}% scale)."
        )
    if bat.get("present") and bat.get("health_pct") is not None:
        if bat["health_pct"] >= 80:
            pros.append(
                f"Healthy battery cells: {bat.get('full_charge_mwh')} / {bat.get('design_mwh')} mWh ({bat['health_pct']}% health)."
            )
        else:
            cons.append(f"Notable battery wear: current capacity is {bat['health_pct']}% of design.")
    if sys_drive and float(sys_drive.get("free_pct", 100)) < 15:
        cons.append(
            f"System drive in SSD drop-off zone: {sys_drive['letter']} has only {sys_drive['free_gb']} GB ({sys_drive['free_pct']}%) free (<15% degrades NVMe SLC cache)."
        )

    # 100-point transparent rubric: Storage(25) + Memory(25) + GPU/Display(20) + Battery(15) + System(15)
    free_pct = float(sys_drive["free_pct"]) if sys_drive else 100.0
    score_storage = 25 if free_pct >= 20 else (18 if free_pct >= 15 else 10)

    mem_used = float(mem.get("used_pct") or 0)
    score_mem = 25 if mem_used < 65 else (18 if mem_used < 78 else 10)

    score_gpu_disp = 20
    drv_date = str(hw.get("gpu_driver_date") or "")
    if drv_date and drv_date < "2024-06-01":
        score_gpu_disp -= 8
    if disp.get("acm_supported") and not disp.get("acm_enabled"):
        score_gpu_disp -= 3
    if any("f.lux" in s.lower() for s in startup):
        score_gpu_disp -= 3
    score_gpu_disp = max(0, score_gpu_disp)

    score_bat = 15
    if bat.get("present") and bat.get("plugged_in") and (bat.get("charge_pct") or 0) >= 92:
        score_bat -= 4
    if bat.get("present") and bat.get("health_pct") is not None and bat["health_pct"] < 75:
        score_bat -= 4
    score_bat = max(0, score_bat)

    score_sys = 15
    if sec.get("hvci_enabled"):
        score_sys -= 5

    total_score = max(0, min(100, score_storage + score_mem + score_gpu_disp + score_bat + score_sys))

    green_items: list[dict[str, Any]] = []
    yellow_items: list[dict[str, Any]] = []

    # Green items (guarded by is_protected_path)
    for h in data.get("top_storage_hogs", []):
        path_str = str(h.get("path", ""))
        if h.get("tier") == "green" and not is_protected_path(path_str):
            cmd = (
                f'Remove-Item "{path_str}" -Recurse -Force'
                if os_family == "Windows"
                else f'trash "{path_str}"'
            )
            green_items.append(
                {
                    "id": f"green-{len(green_items) + 1}",
                    "title": f"Clean {h['name']}",
                    "category": "Storage Cleanup",
                    "size_gb": h["size_gb"],
                    "score_gain": 2,
                    "path": path_str,
                    "summary": "Pure temporary/cache directory regenerated automatically with zero functional impact.",
                    "command": cmd,
                }
            )

    missing_caches = [k for k, v in caches.items() if not v]
    has_secondary_drive = len(drives) > 1 and os_family == "Windows"
    if missing_caches and has_secondary_drive:
        sec_letter = drives[1]["letter"]
        green_items.append(
            {
                "id": f"green-{len(green_items) + 1}",
                "title": f"Route {', '.join(missing_caches)} caches to {sec_letter}",
                "category": "Long-Term Automation",
                "size_gb": 0,
                "score_gain": 2,
                "path": f"{sec_letter}\\cache\\",
                "summary": "Prevents Python/Node/HuggingFace/Ollama caches from silently filling the system drive.",
                "command": "; ".join(
                    f'[Environment]::SetEnvironmentVariable("{k}", "{sec_letter}\\cache\\{k.lower()}", "User")'
                    for k in missing_caches
                ),
            }
        )

    if disp.get("acm_supported") and not disp.get("acm_enabled"):
        green_items.append(
            {
                "id": f"green-{len(green_items) + 1}",
                "title": "Enable Windows 11 Auto Color Management (ACM)",
                "category": "GPU & Display",
                "size_gb": 0,
                "score_gain": 3,
                "path": "Settings → System → Display → Color profile",
                "summary": "Your panel supports system-wide 10-bit color management for accurate gradients and color fidelity.",
                "command": "Start-Process ms-settings:display",
            }
        )

    # Yellow items (MANDATORY: pros, cons, rollback)
    if drv_date and drv_date < "2024-06-01":
        yellow_items.append(
            {
                "id": "yellow-gpu-driver",
                "title": f"Update aged GPU driver ({hw.get('gpu_driver_version')} / {drv_date})",
                "category": "GPU & Display",
                "size_gb": 0,
                "score_gain": 8,
                "path": f"Device Manager → Display Adapters → {gpu_name}",
                "summary": f"Current driver dates from {drv_date} (>18 months old), risking Chromium/Electron acceleration leaks.",
                "pros": "Fixes hardware-acceleration memory leaks, improves AV1/Vulkan decode, and unlocks modern ACM/Vari-Bright controls.",
                "cons": "Full driver suite adds 150–250 MB background telemetry (mitigate via Minimal Install); rare OEM sleep quirks.",
                "rollback": "Device Manager → Display Adapters → Properties → Driver → Roll Back Driver.",
                "command": "devmgmt.msc",
            }
        )

    if sec.get("hvci_enabled"):
        yellow_items.append(
            {
                "id": "yellow-hvci",
                "title": "Disable Core Isolation Memory Integrity (HVCI)",
                "category": "System & Performance",
                "size_gb": 0,
                "score_gain": 5,
                "path": "Windows Security → Device Security → Core Isolation",
                "summary": "HVCI virtualizes kernel code checks, adding 5%–10% CPU/memory overhead under heavy concurrency.",
                "pros": "Reclaims ~5%–10% CPU responsiveness and memory bandwidth on 16GB/high-concurrency developer machines.",
                "cons": "Lowers kernel-level isolation against unsigned/malicious drivers; Windows Security shows a dismissible warning.",
                "rollback": "Re-enable Memory Integrity in Windows Security → Core Isolation and reboot.",
                "command": "Start-Process windowsdefender://coreisolation",
            }
        )

    if any("f.lux" in s.lower() for s in startup):
        yellow_items.append(
            {
                "id": "yellow-flux",
                "title": "Disable f.lux startup (resolves ICC LUT conflict)",
                "category": "GPU & Display",
                "size_gb": 0,
                "score_gain": 3,
                "path": r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run\f.lux",
                "summary": "f.lux overwrites the GPU Gamma LUT, conflicting with factory ICC profiles and Win11 ACM.",
                "pros": "Restores factory color accuracy while avoiding double color-temperature transforms.",
                "cons": "Disables automatic extreme warm tint at night (use built-in OS Night Light schedule if needed).",
                "rollback": "Re-open f.lux and re-enable launch at login.",
                "command": 'Remove-ItemProperty -Path "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run" -Name "f.lux"',
            }
        )

    if bat.get("present") and bat.get("plugged_in") and (bat.get("charge_pct") or 0) >= 92:
        yellow_items.append(
            {
                "id": "yellow-battery-cap",
                "title": "Enable 80% Battery Charge Limit",
                "category": "Battery & Thermal",
                "size_gb": 0,
                "score_gain": 4,
                "path": "OEM Power Manager / macOS AlDente",
                "summary": f"Battery is at {bat.get('charge_pct')}% while plugged in; sustained 100% + heat accelerates lithium wear.",
                "pros": "Significantly slows chemical cell degradation and battery swelling for desk-bound laptops.",
                "cons": "Unplugged sessions start at 80% unless you switch back to 100% before travel.",
                "rollback": "Toggle back to Full Charge mode anytime in OEM power settings.",
                "command": "# Open OEM Power Manager (Lenovo Vantage / MyASUS / Mi PC Manager / AlDente) → Set 80% cap",
            }
        )

    for h in data.get("top_storage_hogs", []):
        if h.get("tier") == "yellow" and float(h.get("size_gb", 0)) >= 1.0:
            path_str = str(h["path"])
            yellow_items.append(
                {
                    "id": f"yellow-hog-{len(yellow_items) + 1}",
                    "title": f"Audit & trim {h['name']} ({h['size_gb']} GB)",
                    "category": "Storage Cleanup",
                    "size_gb": h["size_gb"],
                    "score_gain": 2,
                    "path": path_str,
                    "summary": "Large application profile/cache directory; inspect before removing offline data.",
                    "pros": f"Reclaims up to {h['size_gb']} GB on your system volume.",
                    "cons": "Deleting the root profile clears local logins/offline media; clear only Cache subfolders or use in-app settings.",
                    "rollback": "Move to Recycle Bin / Trash instead of permanent delete.",
                    "command": f'explorer "{path_str}"' if os_family == "Windows" else f'open "{path_str}"',
                }
            )

    red_items: list[dict[str, str]] = [
        {
            "title": "OS & Security Core (Windows / Program Files / /System / pagefile.sys)",
            "reason": "Critical operating system binaries and virtual memory structures; never auto-modify.",
        },
        {
            "title": "Chat & Mail Databases (WeChat Files / xwechat_files / Group Containers)",
            "reason": "Encrypted local messaging databases; clear caches only via each app's built-in storage manager.",
        },
        {
            "title": "Knowledge Vaults, Repos & Keys (Obsidian / .git / .ssh / Keychains)",
            "reason": "Irreplaceable user assets and cryptographic credentials; moving paths breaks IDE/Git/SSH links.",
        },
        {
            "title": "AI Agent & CLI Tooling (.claude / .gemini / .codex / .lark-cli / global PATH)",
            "reason": "Active CLI binaries and auth tokens; never delete when uninstalling unrelated desktop apps.",
        },
    ]

    data["diagnosis"] = {
        "health_score": total_score,
        "subscores": {
            "storage": {"score": score_storage, "max": 25},
            "memory": {"score": score_mem, "max": 25},
            "gpu_display": {"score": score_gpu_disp, "max": 20},
            "battery": {"score": score_bat, "max": 15},
            "system": {"score": score_sys, "max": 15},
        },
        "hardware_pros": pros,
        "hardware_cons": cons,
        "green": green_items,
        "yellow": yellow_items,
        "red": red_items,
    }
    return data


def sanitize_report_data(data: dict[str, Any]) -> dict[str, Any]:
    """Redact hostname and local user home paths so reports can be shared safely."""
    home_str = str(Path.home())
    home_fwd = home_str.replace("\\", "/")

    def _scrub(obj: Any) -> Any:
        if isinstance(obj, str):
            s = obj.replace(home_str, "<USER_HOME>").replace(home_fwd, "<USER_HOME>")
            return s
        if isinstance(obj, list):
            return [_scrub(x) for x in obj]
        if isinstance(obj, dict):
            return {k: _scrub(v) for k, v in obj.items()}
        return obj

    cleaned = _scrub(data)
    if isinstance(cleaned, dict) and isinstance(cleaned.get("meta"), dict):
        cleaned["meta"]["hostname"] = "WORKSTATION-01"
    return cleaned


def run_scan(fast: bool = False, sanitize: bool = False) -> dict[str, Any]:
    """Dispatch OS-appropriate read-only scan and run diagnosis enrichment."""
    sys_name = platform.system().lower()
    if "windows" in sys_name:
        raw = scan_windows(fast=fast)
    elif "darwin" in sys_name:
        raw = scan_macos(fast=fast)
    else:
        raw = scan_linux(fast=fast)

    enriched = enrich_diagnosis(raw)
    if sanitize:
        enriched = sanitize_report_data(enriched)
    return enriched


def main() -> None:
    parser = argparse.ArgumentParser(description="100% Read-Only PC/Mac/Linux Health Scanner")
    parser.add_argument("--out", required=True, help="Output JSON path")
    parser.add_argument("--fast", action="store_true", help="Skip deep directory size walks")
    parser.add_argument("--sanitize", action="store_true", help="Redact hostname and local user paths")
    args = parser.parse_args()

    t0 = time.perf_counter()
    enriched = run_scan(fast=args.fast, sanitize=args.sanitize)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"SCAN_OK: {out_path} (Score: {enriched['diagnosis']['health_score']}/100, Elapsed: {elapsed_ms}ms)"
    )


if __name__ == "__main__":
    main()
