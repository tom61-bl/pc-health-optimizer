# Platform Optimization Playbooks (Windows & macOS)

## Windows 11 Deep Checkup & Tuning

### 1. Hardware & Ceiling Detection
- **RAM**: Check `Win32_PhysicalMemory` (`Capacity`, `Speed`, `DeviceLocator`, `PartNumber`). Identify if LPDDR5/LPDDR4X soldered (non-upgradable) — if 16GB soldered, advise "Cloud API LLM + Local Lightweight Execution" architecture for AI Agents rather than local 7B+ LLMs.
- **SSD**: Check `Get-Volume` free %. Flag `< 15%` free on system NVMe as **SLC cache degradation / write amplification zone**.
- **GPU**: Check `Win32_VideoController` (`DriverVersion`, `DriverDate`, `AdapterRAM`) and `nvidia-smi` if NVIDIA dGPU exists. Flag drivers > 18 months old on modern Win11 builds.
- **Battery**: Run `powercfg /batteryreport` (read-only) to extract `Design Capacity`, `Full Charge Capacity`, health %, and recent trend. If plugged in at `>90%` regularly, recommend manufacturer 80% charge cap (Mi PC Manager / Lenovo Vantage / MyASUS).
- **Display**: Read EDID via `WmiMonitorID` (`ManufacturerName`, `UserFriendlyName`) + active resolution/refresh/DPI scaling + `C:\Windows\System32\spool\drivers\color` ICC profiles + `MonitorDataStore` (`AutoColorManagementSupported`, `AutoColorManagementEnabled`). Flag `f.lux` LUT conflicts with factory ICC profiles.

### 2. Hidden Traps to Verify Empirically
- **Startup Reality**: Check BOTH `HKCU/HKLM\...\Run` AND `Explorer\StartupApproved\Run` (`02` = enabled, `03` = disabled) AND Scheduled Tasks (`Get-ScheduledTask`).
- **Antivirus Conflict**: Run `Get-MpComputerStatus` (`RealTimeProtectionEnabled`, `AMRunningMode`). If `AMRunningMode == Passive Mode`, Defender is NOT fighting third-party AV in real time — only advise disabling periodic scanning and adding dev/agent dirs to AV exclusions.
- **HVCI / VBS**: Check `Win32_DeviceGuard` (`VirtualizationBasedSecurityStatus`) and `HypervisorEnforcedCodeIntegrity\Enabled`.
- **Display Tuning**: AMD laptops → update via **Minimal Install** (avoid Full Install telemetry/overlay bloat) → set **Vari-Bright = 0** → enable Win11 **Auto Color Management (ACM)**.
- **Power & Thermal**: Check `powercfg /a` (warn about `S0 Modern Standby` heat in backpacks). For 3+ year old laptops, recommend physical dusting + Honeywell **PTM7950** phase-change thermal pad.

### 3. Long-Term Auto-Routing (Zero-Maintenance Setup)
- Move Known Folders (`Desktop`, `Downloads`, `Documents`, `Pictures`, `Videos`, `Music`) to secondary partition (`D:`) if present.
- Route browser caches via shortcut arg `--disk-cache-dir="D:\BrowserCache"` (note: space before `--`, NO space around `=`).
- Route dev/AI caches via User env vars: `PIP_CACHE_DIR`, `UV_CACHE_DIR`, `npm_config_cache`, `HF_HOME`, `OLLAMA_MODELS`.
- Enable Windows **Storage Sense** (auto-clean Temp every 30 days).

## macOS Deep Checkup & Tuning
- **Hardware**: `system_profiler SPHardwareDataType SPDisplaysDataType SPPowerDataType`, `vm_stat`, `df -h`.
- **Storage Hogs**: `~/Library/Caches`, `~/Library/Containers` (WeChat, Bilibili, Lark), `~/Library/Developer/Xcode/DerivedData`, Homebrew cache (`~/Library/Caches/Homebrew`), Docker `Docker.raw`, `~/.cache` (pip/uv/hf).
- **Battery**: Check `MaxCapacity` vs `DesignCapacity` and `CycleCount`; recommend macOS Optimized Battery Charging or AlDente (80% cap) for desk-bound Macs.
- **Safety**: Never delete `~/Library/Group Containers` chat databases or Keychains; use `trash` (Finder Trash) over `rm -rf`.
