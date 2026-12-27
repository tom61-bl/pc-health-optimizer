# PC Health & Optimization Report — ThinkBook 14+ Gen 6 (Ryzen 7)

> Scanned: `2026-12-27 10:15:00` | Host: `WORKSTATION-01` | OS: `Microsoft Windows 11 Pro (Build 26100)` | **Health Score: `47 / 100`**

---

## 1. Hardware Portrait & Physical Ceilings

| Dimension | Detected Specification |
| :--- | :--- |
| **CPU** | AMD Ryzen 7 8845HS w/ Radeon 780M Graphics (8C/16T) |
| **GPU** | AMD Radeon 780M Graphics (Driver `31.0.21912.14`, Date `2024-02-18`) |
| **RAM** | 16GB LPDDR5X-7500 (4ch, Soldered) (Used: **78.8%**, Free: 3.4 GB) |
| **Storage** | Samsung PM9A1 NVMe SSD (1000GB NVMe) (Health: Healthy) |
| **Battery** | **92.5%** (78625 / 85000 mWh) · Charge: 96% |
| **Display** | CSOT 3.0K 120Hz (3072x1920 @ 120Hz, 200% scale, ACM Off) |

### Core Strengths
- ✅ Strong multi-core CPU: AMD Ryzen 7 8845HS w/ Radeon 780M Graphics (8C/16T) — ample headroom for parallel AI agents and builds.
- ✅ Efficient integrated GPU: AMD Radeon 780M Graphics handles browser hardware acceleration and video decode smoothly.
- ✅ Healthy battery cells: 78625 / 85000 mWh (92.5% health).

### Physical Ceilings & Bottlenecks
- ⚠️ Physical RAM ceiling: 16GB LPDDR5X-7500 (4ch, Soldered) cannot be upgraded; pair cloud LLM APIs with lightweight local execution instead of 7B+ local models.
- ⚠️ No discrete GPU: shared system memory limits local deep-learning training or heavy local LLMs.
- ⚠️ System drive in SSD drop-off zone: C: has only 31.0 GB (12.4%) free (<15% degrades NVMe SLC cache).

---

## 2. Storage Health & Memory Telemetry

| Volume | Used / Total | Free | Free % |
| :--- | :--- | :--- | :--- |
| `C:` Windows-SSD | 219.0 / 250.0 GB | **31.0 GB** | 🔴 12.4% |
| `D:` Data-Dev | 294.8 / 703.0 GB | **408.2 GB** | 🟢 58.1% |

---

## 3. Three-Tier Optimization Center

### 🟢 Safe

- **Clean Windows Temp Directory** (Storage Cleanup, ~`4.8 GB` / `+2` pts)
  - Path: `<USER_HOME>\AppData\Local\Temp`
  - Summary: Pure temporary/cache directory regenerated automatically with zero functional impact.
  - Command: `Remove-Item "<USER_HOME>\AppData\Local\Temp" -Recurse -Force`
- **Clean AMD Driver Extraction (C:\AMD)** (Storage Cleanup, ~`2.4 GB` / `+2` pts)
  - Path: `C:\AMD`
  - Summary: Pure temporary/cache directory regenerated automatically with zero functional impact.
  - Command: `Remove-Item "C:\AMD" -Recurse -Force`
- **Clean pip / uv Local Cache** (Storage Cleanup, ~`3.1 GB` / `+2` pts)
  - Path: `<USER_HOME>\AppData\Local\pip`
  - Summary: Pure temporary/cache directory regenerated automatically with zero functional impact.
  - Command: `Remove-Item "<USER_HOME>\AppData\Local\pip" -Recurse -Force`
- **Route PIP_CACHE_DIR, UV_CACHE_DIR, npm_config_cache, HF_HOME, OLLAMA_MODELS caches to D:** (Long-Term Automation, ~`0 GB` / `+2` pts)
  - Path: `D:\cache\`
  - Summary: Prevents Python/Node/HuggingFace/Ollama caches from silently filling the system drive.
  - Command: `[Environment]::SetEnvironmentVariable("PIP_CACHE_DIR", "D:\cache\pip_cache_dir", "User"); [Environment]::SetEnvironmentVariable("UV_CACHE_DIR", "D:\cache\uv_cache_dir", "User"); [Environment]::SetEnvironmentVariable("npm_config_cache", "D:\cache\npm_config_cache", "User"); [Environment]::SetEnvironmentVariable("HF_HOME", "D:\cache\hf_home", "User"); [Environment]::SetEnvironmentVariable("OLLAMA_MODELS", "D:\cache\ollama_models", "User")`
- **Enable Windows 11 Auto Color Management (ACM)** (GPU & Display, ~`0 GB` / `+3` pts)
  - Path: `Settings → System → Display → Color profile`
  - Summary: Your panel supports system-wide 10-bit color management for accurate gradients and color fidelity.
  - Command: `Start-Process ms-settings:display`

### 🟡 Approval

- **Update aged GPU driver (31.0.21912.14 / 2024-02-18)** (GPU & Display, `+8` pts)
  - Location: `Device Manager → Display Adapters → AMD Radeon 780M Graphics`
  - **Pros**: Fixes hardware-acceleration memory leaks, improves AV1/Vulkan decode, and unlocks modern ACM/Vari-Bright controls.
  - **Risks / Trade-offs**: Full driver suite adds 150–250 MB background telemetry (mitigate via Minimal Install); rare OEM sleep quirks.
  - **Rollback**: Device Manager → Display Adapters → Properties → Driver → Roll Back Driver.
- **Disable Core Isolation Memory Integrity (HVCI)** (System & Performance, `+5` pts)
  - Location: `Windows Security → Device Security → Core Isolation`
  - **Pros**: Reclaims ~5%–10% CPU responsiveness and memory bandwidth on 16GB/high-concurrency developer machines.
  - **Risks / Trade-offs**: Lowers kernel-level isolation against unsigned/malicious drivers; Windows Security shows a dismissible warning.
  - **Rollback**: Re-enable Memory Integrity in Windows Security → Core Isolation and reboot.
- **Disable f.lux startup (resolves ICC LUT conflict)** (GPU & Display, `+3` pts)
  - Location: `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\f.lux`
  - **Pros**: Restores factory color accuracy while avoiding double color-temperature transforms.
  - **Risks / Trade-offs**: Disables automatic extreme warm tint at night (use built-in OS Night Light schedule if needed).
  - **Rollback**: Re-open f.lux and re-enable launch at login.
- **Enable 80% Battery Charge Limit** (Battery & Thermal, `+4` pts)
  - Location: `OEM Power Manager / macOS AlDente`
  - **Pros**: Significantly slows chemical cell degradation and battery swelling for desk-bound laptops.
  - **Risks / Trade-offs**: Unplugged sessions start at 80% unless you switch back to 100% before travel.
  - **Rollback**: Toggle back to Full Charge mode anytime in OEM power settings.
- **Audit & trim Chrome User Data (6.4 GB)** (Storage Cleanup, `+2` pts)
  - Location: `<USER_HOME>\AppData\Local\Google\Chrome`
  - **Pros**: Reclaims up to 6.4 GB on your system volume.
  - **Risks / Trade-offs**: Deleting the root profile clears local logins/offline media; clear only Cache subfolders or use in-app settings.
  - **Rollback**: Move to Recycle Bin / Trash instead of permanent delete.
- **Audit & trim Spotify Offline Cache (3.8 GB)** (Storage Cleanup, `+2` pts)
  - Location: `<USER_HOME>\AppData\Local\Spotify`
  - **Pros**: Reclaims up to 3.8 GB on your system volume.
  - **Risks / Trade-offs**: Deleting the root profile clears local logins/offline media; clear only Cache subfolders or use in-app settings.
  - **Rollback**: Move to Recycle Bin / Trash instead of permanent delete.

### 🔴 Protected

- 🔒 **OS & Security Core (Windows / Program Files / /System / pagefile.sys)**: Critical operating system binaries and virtual memory structures; never auto-modify.
- 🔒 **Chat & Mail Databases (WeChat Files / xwechat_files / Group Containers)**: Encrypted local messaging databases; clear caches only via each app's built-in storage manager.
- 🔒 **Knowledge Vaults, Repos & Keys (Obsidian / .git / .ssh / Keychains)**: Irreplaceable user assets and cryptographic credentials; moving paths breaks IDE/Git/SSH links.
- 🔒 **AI Agent & CLI Tooling (.claude / .gemini / .codex / .lark-cli / global PATH)**: Active CLI binaries and auth tokens; never delete when uninstalling unrelated desktop apps.
