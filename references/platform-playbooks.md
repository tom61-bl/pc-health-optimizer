# Platform Deep-Dive Playbooks (Manual Checks Beyond `scan_system.py`)

`scan_system.py` already automates CPU/GPU/RAM/SSD/Battery/Display/HVCI/Defender/Startup/Cache telemetry. Use this playbook ONLY for supplemental manual checks or execution guidance after user approval.

## Windows 11
- **NVIDIA dGPU Check**: `nvidia-smi --query-gpu=name,driver_version,temperature.gpu,memory.used,memory.total --format=csv`
- **Modern Standby / Sleep Check**: `powercfg /a` — if `S0 Low Power Idle` is active, warn about laptop backpack heat when closing the lid on AC power.
- **Scheduled Task Audit**: `Get-ScheduledTask | Where-Object { $_.State -eq 'Ready' -and $_.TaskPath -notlike '\Microsoft\*' }`
- **Defender Passive Mode**: If `AMRunningMode == Passive Mode`, Defender is not conflicting with 3rd-party AV; only disable periodic scanning and add dev/agent directories to exclusions.
- **AMD / Display Tuning**: Prefer **Minimal Install** for AMD Adrenalin → set `Vari-Bright = 0` → enable Win11 **Auto Color Management (ACM)** → avoid `f.lux` overriding factory ICC LUTs.
- **Thermal & Battery Longevity**: Enable OEM 80% charge cap for desk-bound laptops; for 3+ year old laptops, recommend dusting + Honeywell **PTM7950** phase-change pad.
- **Zero-Maintenance Storage Routing**: Move Known Folders (`Downloads`, `Documents`, `Pictures`, `Videos`) to secondary drive; add `--disk-cache-dir="D:\BrowserCache"` (space before `--`, no space around `=`); enable **Storage Sense** (30-day Temp cleanup).

## macOS
- **Deep Telemetry**: `system_profiler SPHardwareDataType SPDisplaysDataType SPPowerDataType`, `pmset -g batt`, `vm_stat`.
- **Common Storage Hogs**: `~/Library/Developer/Xcode/DerivedData`, `~/Library/Caches/Homebrew`, `~/Library/Containers/com.docker.docker/Data/vms`, `~/Library/Caches`.
- **Battery Longevity**: Enable macOS Optimized Battery Charging or AlDente (80% cap) for plugged-in Macs.
- **Safe Deletion**: Use `trash <path>` (Finder Trash) instead of `rm -rf`; never touch `~/Library/Group Containers` chat databases or Keychains.

## Linux
- **Deep Telemetry**: `lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINT,MODEL`, `free -h`, `systemctl list-unit-files --state=enabled`.
- **Safe Cleanup**: `journalctl --vacuum-time=14d` (Yellow), `apt autoremove` / `dnf clean all` (Yellow), `~/.cache/pip` & `~/.cache/uv` (Green).
