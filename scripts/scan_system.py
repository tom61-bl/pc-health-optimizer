#!/usr/bin/env python3
"""
PC Health & Performance Optimizer — 100% Read-Only System Scanner.
Pure Python standard library (no third-party dependencies).
Supports Windows (PowerShell/CIM) and macOS (system_profiler/df).
"""

import argparse
import base64
import datetime
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def run_ps(script: str, timeout: int = 45) -> str:
    full_script = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n$ErrorActionPreference='SilentlyContinue'\n" + script
    encoded = base64.b64encode(full_script.encode("utf-16-le")).decode("ascii")
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
        return res.stdout.strip()
    except Exception:
        return ""


def run_ps_json(script: str, timeout: int = 45):
    wrapped = "& {\n" + script + "\n} | ConvertTo-Json -Depth 4 -Compress"
    out = run_ps(wrapped, timeout=timeout)
    if not out:
        return None
    try:
        return json.loads(out)
    except Exception:
        return None


def safe_dir_size_gb(path: Path, max_files: int = 120000) -> float:
    total = 0
    count = 0
    try:
        for root, _, files in os.walk(path):
            for f in files:
                count += 1
                if count > max_files:
                    return round(total / (1024 ** 3), 2)
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
    except OSError:
        pass
    return round(total / (1024 ** 3), 2)


def scan_windows() -> dict:
    data = {
        "meta": {
            "os_family": "Windows",
            "scanned_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "hostname": platform.node(),
        },
        "hardware": {},
        "memory": {},
        "drives": [],
        "battery": {},
        "display": {},
        "security": {},
        "startup_enabled": [],
        "caches": {},
        "top_storage_hogs": [],
    }

    # 1. Core System, CPU, OS, GPU, RAM
    core = run_ps_json(r"""
$cs = Get-CimInstance Win32_ComputerSystem
$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$bios = Get-CimInstance Win32_BIOS
$ram = @(Get-CimInstance Win32_PhysicalMemory | Select-Object Capacity, Speed, PartNumber, DeviceLocator, SMBIOSMemoryType)
$gpus = @(Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM, DriverVersion, DriverDate, CurrentHorizontalResolution, CurrentVerticalResolution, CurrentRefreshRate, Status)
$procs = @(Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 8 Name, @{N='RAM_MB';E={[math]::Round($_.WorkingSet64/1MB,1)}})
$vols = @(Get-Volume | Where-Object { $_.DriveLetter } | Select-Object DriveLetter, FileSystemLabel, @{N='Free_GB';E={[math]::Round($_.SizeRemaining/1GB,2)}}, @{N='Total_GB';E={[math]::Round($_.Size/1GB,2)}}, HealthStatus)
$disks = @(Get-PhysicalDisk | Select-Object FriendlyName, MediaType, BusType, HealthStatus, @{N='Size_GB';E={[math]::Round($_.Size/1GB,0)}})
[PSCustomObject]@{
    Manufacturer = $cs.Manufacturer
    Model = $cs.Model
    BIOS = $bios.SMBIOSBIOSVersion
    OSCaption = $os.Caption
    OSBuild = $os.BuildNumber
    TotalRAM_GB = [math]::Round($os.TotalVisibleMemorySize / 1MB, 2)
    FreeRAM_GB = [math]::Round($os.FreePhysicalMemory / 1MB, 2)
    CPUName = $cpu.Name.Trim()
    CPUCores = $cpu.NumberOfCores
    CPUThreads = $cpu.NumberOfLogicalProcessors
    Virtualization = $cpu.VirtualizationFirmwareEnabled
    RAMModules = $ram
    GPUs = $gpus
    TopProcesses = $procs
    Volumes = $vols
    PhysicalDisks = $disks
}
""")
    if core:
        total_ram = float(core.get("TotalRAM_GB") or 0)
        free_ram = float(core.get("FreeRAM_GB") or 0)
        used_pct = round(((total_ram - free_ram) / total_ram) * 100, 1) if total_ram > 0 else 0
        ram_mods = core.get("RAMModules") or []
        if isinstance(ram_mods, dict):
            ram_mods = [ram_mods]
        ram_speed = ram_mods[0].get("Speed") if ram_mods else None
        ram_type_code = ram_mods[0].get("SMBIOSMemoryType") if ram_mods else None
        ram_type_map = {26: "DDR4", 34: "DDR5", 35: "LPDDR5", 30: "LPDDR4"}
        ram_type = ram_type_map.get(ram_type_code, "LPDDR/DDR")
        soldered = ram_type.startswith("LP") or len(ram_mods) >= 4

        gpus = core.get("GPUs") or []
        if isinstance(gpus, dict):
            gpus = [gpus]
        primary_gpu = next((g for g in gpus if g.get("CurrentHorizontalResolution")), gpus[0] if gpus else {})
        drv_date_raw = str(primary_gpu.get("DriverDate") or "")
        drv_date = drv_date_raw
        m = re.search(r"/Date\((\d+)\)/", drv_date_raw)
        if m:
            dt = datetime.datetime.fromtimestamp(int(m.group(1)) / 1000)
            drv_date = dt.strftime("%Y-%m-%d")

        disks = core.get("PhysicalDisks") or []
        if isinstance(disks, dict):
            disks = [disks]
        primary_disk = disks[0] if disks else {}

        data["hardware"] = {
            "manufacturer": core.get("Manufacturer", ""),
            "model": core.get("Model", "Windows PC"),
            "bios": core.get("BIOS", ""),
            "os": f"{core.get('OSCaption', 'Windows')} (Build {core.get('OSBuild', '')})",
            "cpu": core.get("CPUName", ""),
            "cpu_cores": core.get("CPUCores", 0),
            "cpu_threads": core.get("CPUThreads", 0),
            "virtualization": bool(core.get("Virtualization", False)),
            "ram_total_gb": total_ram,
            "ram_spec": f"{int(round(total_ram))}GB {ram_type}-{ram_speed or '?'} ({len(ram_mods)} 通道{'，板载不可升级' if soldered else ''})",
            "ram_soldered": soldered,
            "gpu_name": primary_gpu.get("Name", "Unknown GPU"),
            "gpu_driver_version": primary_gpu.get("DriverVersion", ""),
            "gpu_driver_date": drv_date,
            "gpu_all": [g.get("Name", "") for g in gpus],
            "disk_model": f"{primary_disk.get('FriendlyName', 'NVMe SSD')} ({primary_disk.get('Size_GB', '?')}GB {primary_disk.get('BusType', '')})",
            "disk_health": primary_disk.get("HealthStatus", "Unknown"),
        }
        data["memory"] = {
            "total_gb": total_ram,
            "free_gb": free_ram,
            "used_gb": round(total_ram - free_ram, 2),
            "used_pct": used_pct,
            "top_processes": core.get("TopProcesses") or [],
        }
        vols = core.get("Volumes") or []
        if isinstance(vols, dict):
            vols = [vols]
        for v in vols:
            t_gb = float(v.get("Total_GB") or 0)
            f_gb = float(v.get("Free_GB") or 0)
            f_pct = round((f_gb / t_gb) * 100, 1) if t_gb > 0 else 0
            data["drives"].append({
                "letter": f"{v.get('DriveLetter', '')}:",
                "label": v.get("FileSystemLabel") or "",
                "total_gb": t_gb,
                "free_gb": f_gb,
                "used_gb": round(t_gb - f_gb, 2),
                "free_pct": f_pct,
                "health": v.get("HealthStatus", "Healthy"),
            })

    # 2. Battery (WMI + powercfg /batteryreport for DesignCapacity)
    bat = run_ps_json(r"""
$b = Get-CimInstance Win32_Battery | Select-Object -First 1
$full = Get-CimInstance -Namespace root\wmi -ClassName BatteryFullChargedCapacity | Select-Object -First 1
$st = Get-CimInstance -Namespace root\wmi -ClassName BatteryStatus | Select-Object -First 1
[PSCustomObject]@{
    Name = $b.Name
    ChargePct = $b.EstimatedChargeRemaining
    FullCharge_mWh = $full.FullChargedCapacity
    PowerOnline = $st.PowerOnline
}
""")
    design_mwh = None
    try:
        tmp_bat = Path(tempfile.gettempdir()) / "pc_doctor_battery_report.html"
        subprocess.run(["powercfg", "/batteryreport", "/output", str(tmp_bat)], capture_output=True, timeout=20)
        if tmp_bat.exists():
            txt = tmp_bat.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"DESIGN CAPACITY.*?([\d,]+)\s*mWh", txt, re.S | re.I)
            if m:
                design_mwh = int(m.group(1).replace(",", ""))
            tmp_bat.unlink(missing_ok=True)
    except Exception:
        pass
    if bat and bat.get("FullCharge_mWh"):
        full_mwh = int(bat["FullCharge_mWh"])
        health_pct = round((full_mwh / design_mwh) * 100, 2) if design_mwh else None
        data["battery"] = {
            "present": True,
            "name": bat.get("Name", ""),
            "design_mwh": design_mwh,
            "full_charge_mwh": full_mwh,
            "health_pct": health_pct,
            "charge_pct": bat.get("ChargePct"),
            "plugged_in": bool(bat.get("PowerOnline")),
        }
    else:
        data["battery"] = {"present": False}

    # 3. Display, EDID, ICC, ACM, Security, Startup
    extra = run_ps_json(r"""
$edid = Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorID | Select-Object -First 1
$panel = if ($edid) { ($edid.UserFriendlyName | Where-Object { $_ -ne 0 } | ForEach-Object { [char]$_ }) -join '' } else { '' }
$dpi = (Get-ItemProperty "HKCU:\Control Panel\Desktop\WindowMetrics" -Name AppliedDPI).AppliedDPI
$icm = (Get-ChildItem "HKCU:\Software\Microsoft\Windows NT\CurrentVersion\ICM\ProfileAssociations\Display" -Recurse | ForEach-Object { (Get-ItemProperty $_.PSPath).ICMProfile } | Where-Object { $_ } | Select-Object -First 1)
$acmRow = Get-ChildItem "HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\MonitorDataStore" | ForEach-Object { Get-ItemProperty $_.PSPath } | Where-Object { $_.AutoColorManagementSupported -eq 1 } | Select-Object -First 1
$hvci = (Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity").Enabled
$mp = Get-MpComputerStatus | Select-Object RealTimeProtectionEnabled, AMRunningMode, IsTamperProtected

# Active startup items (HKCU Run where not disabled in StartupApproved)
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
""")
    if extra:
        gpu_res = f"{primary_gpu.get('CurrentHorizontalResolution', '')}x{primary_gpu.get('CurrentVerticalResolution', '')}" if core else ""
        gpu_hz = primary_gpu.get("CurrentRefreshRate", "") if core else ""
        scale_pct = int(round((int(extra.get("DPI") or 96) / 96) * 100))
        data["display"] = {
            "panel": extra.get("Panel", ""),
            "resolution": gpu_res,
            "refresh_hz": gpu_hz,
            "scale_pct": scale_pct,
            "icc_profile": extra.get("ICC", ""),
            "acm_supported": bool(extra.get("ACMSupported")),
            "acm_enabled": bool(extra.get("ACMEnabled")),
        }
        data["security"] = {
            "hvci_enabled": bool(extra.get("HVCIEnabled")),
            "defender_mode": extra.get("DefenderMode", ""),
            "defender_realtime": bool(extra.get("DefenderRealTime")),
        }
        st = extra.get("EnabledStartup") or []
        data["startup_enabled"] = [st] if isinstance(st, str) else st

    # 4. Dev & AI Cache Env Vars
    for var in ["PIP_CACHE_DIR", "UV_CACHE_DIR", "npm_config_cache", "HF_HOME", "OLLAMA_MODELS"]:
        data["caches"][var] = os.environ.get(var, "")

    # 5. Quick Top Storage Hogs check (Known safe-to-measure user caches)
    user_home = Path.home()
    candidates = [
        ("Chrome 用户数据", user_home / "AppData/Local/Google", "yellow"),
        ("Tabbit 浏览器数据", user_home / "AppData/Local/Tabbit", "yellow"),
        ("DoubaoWork 数据", user_home / "DoubaoWork", "yellow"),
        ("Doubao 缓存", user_home / "AppData/Local/Doubao", "yellow"),
        ("Spotify 缓存", user_home / "AppData/Local/Spotify", "yellow"),
        ("Perplexity 数据", user_home / "AppData/Local/Perplexity", "yellow"),
        ("钉钉数据", user_home / "AppData/Roaming/DingTalk", "yellow"),
        ("飞书桌面残留 (LarkShell)", user_home / "AppData/Roaming/LarkShell", "yellow"),
        ("Windows 临时目录 (Temp)", user_home / "AppData/Local/Temp", "green"),
        ("AMD 解压残留 (C:\\AMD)", Path("C:/AMD"), "green"),
    ]
    hogs = []
    for label, p, tier in candidates:
        if p.exists():
            gb = safe_dir_size_gb(p, max_files=60000)
            if gb >= 0.05:
                hogs.append({"name": label, "path": str(p), "size_gb": gb, "tier": tier})
    hogs.sort(key=lambda x: x["size_gb"], reverse=True)
    data["top_storage_hogs"] = hogs[:8]

    return data


def scan_macos() -> dict:
    # Minimal read-only macOS fallback
    total, used, free = shutil.disk_usage("/")
    return {
        "meta": {
            "os_family": "macOS",
            "scanned_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "hostname": platform.node(),
        },
        "hardware": {
            "model": platform.machine() + " Mac",
            "os": f"macOS {platform.mac_ver()[0]}",
            "cpu": platform.processor(),
            "ram_total_gb": 0,
        },
        "memory": {"total_gb": 0, "free_gb": 0, "used_gb": 0, "used_pct": 0, "top_processes": []},
        "drives": [{
            "letter": "/",
            "label": "Macintosh HD",
            "total_gb": round(total / 1e9, 1),
            "free_gb": round(free / 1e9, 1),
            "used_gb": round(used / 1e9, 1),
            "free_pct": round((free / total) * 100, 1),
            "health": "Healthy",
        }],
        "battery": {"present": False},
        "display": {},
        "security": {},
        "startup_enabled": [],
        "caches": {},
        "top_storage_hogs": [],
    }


def enrich_diagnosis(data: dict) -> dict:
    """Compute transparent 100-point score, hardware pros/cons, and Green/Yellow/Red items."""
    hw = data.get("hardware", {})
    mem = data.get("memory", {})
    drives = data.get("drives", [])
    bat = data.get("battery", {})
    disp = data.get("display", {})
    sec = data.get("security", {})
    startup = data.get("startup_enabled", [])
    caches = data.get("caches", {})

    c_drive = next((d for d in drives if d["letter"].upper().startswith("C")), drives[0] if drives else None)

    # Hardware Pros & Cons
    pros, cons = [], []
    if (hw.get("cpu_cores") or 0) >= 8:
        pros.append(f"CPU 算力充沛：{hw.get('cpu')}（{hw.get('cpu_cores')}核{hw.get('cpu_threads')}线程），跑多 Agent 编排与编译游刃有余。")
    if hw.get("ram_soldered") and (hw.get("ram_total_gb") or 0) <= 16.5:
        cons.append(f"物理天花板：{hw.get('ram_spec')}，无法加装内存；跑多 Agent 必须走「云端 API + 本机轻量执行」，不宜本机硬扛 7B+ 大模型。")
    if "Radeon" in str(hw.get("gpu_name", "")) and "RX" not in str(hw.get("gpu_name", "")):
        pros.append(f"核显能效高：{hw.get('gpu_name')} 满足浏览器硬件加速、高清硬解与日常办公。")
        cons.append("无独立显卡：核显共享系统内存，不适合本地大型深度学习训练或高显存本地 LLM。")
    if disp.get("resolution") and ("3200" in disp["resolution"] or "2880" in disp["resolution"] or "3840" in disp["resolution"]):
        pros.append(f"顶级高分高刷屏：{disp.get('panel') or '高分屏'}（{disp.get('resolution')} @ {disp.get('refresh_hz')}Hz，{disp.get('scale_pct')}% 缩放，挂载 {disp.get('icc_profile') or '系统色彩'}）。")
    if bat.get("present") and bat.get("health_pct"):
        if bat["health_pct"] >= 80:
            pros.append(f"电池电芯健康：满充容量 {bat['full_charge_mwh']} / {bat['design_mwh']} mWh（健康度 {bat['health_pct']}%）。")
        else:
            cons.append(f"电池已有明显衰减：当前健康度 {bat['health_pct']}%。")
    if c_drive and c_drive["free_pct"] < 15:
        cons.append(f"系统盘告急：{c_drive['letter']} 仅剩 {c_drive['free_gb']} GB（{c_drive['free_pct']}%），低于 15% 警戒线易触发 SSD 掉速。")

    # Scoring (100 pts)
    score_storage = 25 if (c_drive and c_drive["free_pct"] >= 20) else (18 if (c_drive and c_drive["free_pct"] >= 15) else 10)
    score_mem = 25 if mem.get("used_pct", 100) < 65 else (18 if mem.get("used_pct", 100) < 78 else 10)
    score_gpu_disp = 20
    if hw.get("gpu_driver_date", "2026") < "2024-06-01":
        score_gpu_disp -= 8
    if disp.get("acm_supported") and not disp.get("acm_enabled"):
        score_gpu_disp -= 3
    if any("f.lux" in s.lower() for s in startup):
        score_gpu_disp -= 3
    score_bat = 15
    if bat.get("present") and bat.get("plugged_in") and (bat.get("charge_pct") or 0) >= 92:
        score_bat -= 4
    score_sys = 15
    if sec.get("hvci_enabled"):
        score_sys -= 5

    total_score = max(0, min(100, score_storage + score_mem + score_gpu_disp + score_bat + score_sys))

    green_items, yellow_items, red_items = [], [], []

    # Green items
    for h in data.get("top_storage_hogs", []):
        if h["tier"] == "green":
            green_items.append({
                "id": f"green-{len(green_items)+1}",
                "title": f"清理 {h['name']}",
                "category": "存储清理",
                "size_gb": h["size_gb"],
                "score_gain": 2,
                "path": h["path"],
                "summary": "纯临时/解压残留目录，删除后系统或软件会自动重建，零功能影响。",
                "command": f'Remove-Item "{h["path"]}" -Recurse -Force',
            })

    missing_caches = [k for k, v in caches.items() if not v]
    if missing_caches:
        green_items.append({
            "id": f"green-{len(green_items)+1}",
            "title": f"将 {', '.join(missing_caches)} 缓存路由至 D 盘",
            "category": "长效自动化",
            "size_gb": 0,
            "score_gain": 2,
            "path": "D:\\cache\\",
            "summary": "提前将开发与 AI 模型缓存目录指到 D 盘，防止后续跑 Agent 撑爆 C 盘。",
            "command": "; ".join([f'[Environment]::SetEnvironmentVariable("{k}", "D:\\cache\\{k.lower()}", "User")' for k in missing_caches]),
        })

    if disp.get("acm_supported") and not disp.get("acm_enabled"):
        green_items.append({
            "id": f"green-{len(green_items)+1}",
            "title": "开启 Windows 11 自动色彩管理（ACM）",
            "category": "屏幕调优",
            "size_gb": 0,
            "score_gain": 3,
            "path": "系统 → 显示 → 颜色配置文件",
            "summary": "本机面板已支持 ACM，开启后全系统启用 10-bit 色彩管道，消除色带并精准还原色彩。",
            "command": "Start-Process ms-settings:display",
        })

    # Yellow items (MUST include pros, cons, rollback)
    if sec.get("hvci_enabled"):
        yellow_items.append({
            "id": "yellow-hvci",
            "title": "关闭内核隔离「内存完整性（HVCI）」",
            "category": "性能释放",
            "size_gb": 0,
            "score_gain": 5,
            "path": "Windows 安全中心 → 设备安全性 → 内核隔离",
            "summary": "当前处于开启状态，虚拟化拦截内核调用会消耗 CPU 响应与内存带宽。",
            "pros": "立竿见影释放约 5%–10% CPU 与内存虚拟化开销，多 Agent 并发更跟手。",
            "cons": "降低对未知恶意内核驱动的底层隔离强度，安全中心会显示常规黄标警告（可点忽略）。",
            "rollback": "随时在内核隔离页面重新打开开关并重启即可恢复。",
            "command": "Start-Process windowsdefender://coreisolation",
        })

    if any("f.lux" in s.lower() for s in startup):
        yellow_items.append({
            "id": "yellow-flux",
            "title": "取消 f.lux 开机自启（避免破坏出厂校色）",
            "category": "屏幕调优",
            "size_gb": 0,
            "score_gain": 3,
            "path": "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run\\f.lux",
            "summary": "f.lux 通过修改显卡 Gamma LUT 调色温，会覆盖屏幕出厂 ICC 校色曲线。",
            "pros": "彻底恢复出厂高色准，且高素质屏自带硬件低蓝光与 DC 调光。",
            "cons": "夜间不会自动极端变黄（如需护眼可用 Windows 自带夜间模式定时替代）。",
            "rollback": "随时重新打开 f.lux 并勾选开机启动。",
            "command": 'Remove-ItemProperty -Path "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run" -Name "f.lux"',
        })

    if bat.get("present") and bat.get("plugged_in") and (bat.get("charge_pct") or 0) >= 92:
        yellow_items.append({
            "id": "yellow-battery-cap",
            "title": "在厂商管家中开启 80% 电池充电上限",
            "category": "电池保养",
            "size_gb": 0,
            "score_gain": 4,
            "path": "小米电脑管家 / 厂商电池保护设置",
            "summary": f"当前电量 {bat.get('charge_pct')}% 且处于插电状态；长期满电 + 高温是锂电池鼓包头号杀手。",
            "pros": "大幅延缓电芯化学衰减与鼓包风险，特别适合长期插电跑 Agent。",
            "cons": "临时拔电外出时起始电量为 80%（外出前提前切回 100% 充满即可）。",
            "rollback": "在厂商管家中一键切回「充满模式」。",
            "command": "# 打开小米电脑管家 -> 电池管理 -> 开启 80% 充电保护",
        })

    for h in data.get("top_storage_hogs", []):
        if h["tier"] == "yellow" and h["size_gb"] >= 1.0:
            yellow_items.append({
                "id": f"yellow-hog-{len(yellow_items)+1}",
                "title": f"核查并按需清理 {h['name']}（{h['size_gb']} GB）",
                "category": "存储清理",
                "size_gb": h["size_gb"],
                "score_gain": 2,
                "path": h["path"],
                "summary": "占用空间较大的应用数据或媒体缓存目录，请确认是否仍需离线数据后再处理。",
                "pros": f"最高可释放约 {h['size_gb']} GB 系统盘空间。",
                "cons": "若直接删整个目录可能清空该应用的本地登录态或离线缓存；建议优先在软件内清缓存或仅删 Cache 子目录。",
                "rollback": "操作前移入回收站（可一键还原）。",
                "command": f'explorer "{h["path"]}"',
            })

    # Red items (Always protected)
    red_items = [
        {"title": "微信聊天数据库 (xwechat_files / WeChat Files)", "reason": "核心个人聊天记录与实时加密库，严禁自动清理或同步至网盘；仅限在微信「设置 → 存储空间」内手动清缓存。"},
        {"title": "知识库与代码仓库 (Obsidian / .git)", "reason": "高价值个人资产，不可自动删除；移动目录会改变仓库路径。"},
        {"title": "Agent 与 CLI 配置 (.claude / .gemini / .lark-cli / npm 全局命令)", "reason": "卸载桌面端软件时严禁连带删除独立的 CLI 二进制与登录凭据目录。"},
        {"title": "已安装软件根目录与系统 PATH 目录 (迁移APP / Tools / 桌面隐藏软件本体)", "reason": "硬移动会立即导致快捷方式、node/git 环境与后台服务崩溃。"},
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


def main():
    parser = argparse.ArgumentParser(description="100% Read-Only PC Health Scanner")
    parser.add_argument("--out", required=True, help="Output JSON path")
    args = parser.parse_args()

    sys_name = platform.system().lower()
    raw = scan_windows() if "windows" in sys_name else scan_macos()
    enriched = enrich_diagnosis(raw)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SCAN_OK: {out_path} (Health Score: {enriched['diagnosis']['health_score']}/100)")


if __name__ == "__main__":
    main()
