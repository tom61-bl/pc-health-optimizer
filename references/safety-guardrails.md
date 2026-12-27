# Safety Guardrails & Three-Tier Classification

Every discovered item MUST be assigned one tier before presenting to the user. Machine-enforced path protection is defined in `scripts/scan_system.py` (`PROTECTED_PATH_PATTERNS`) and verified by `tests/test_guardrails.py`.

## 🟢 Green — Safe / Reversible
- **Pure caches**: Browser `Cache`, `Code Cache`, `GPUCache`, `ShaderCache`, `Service Worker/CacheStorage` (NEVER `Bookmarks`, `Login Data`, `Cookies`, `Extensions`, `Local Storage`).
- **Temp & updater staging**: OS temp dirs, GPU driver extraction folders (`C:\AMD`, `C:\NVIDIA`), orphaned `*-updater` staging dirs when app is closed.
- **Verified empty dirs**: Only after programmatic check confirms recursive `file_count == 0`.
- **Completed installers**: `.exe`/`.msi`/`.dmg`/`.pkg` in Downloads for already-installed software.
- **Non-destructive routing**: User env vars (`PIP_CACHE_DIR`, `UV_CACHE_DIR`, `npm_config_cache`, `HF_HOME`, `OLLAMA_MODELS`) and `--disk-cache-dir` shortcut flag.

## 🟡 Yellow — Explicit Approval + Mandatory Pros / Cons / Rollback
Every Yellow item MUST state: **(1) Path & size, (2) Pros, (3) Cons/Risks, (4) Rollback**.
- **GPU Driver Update**: *Pros*: fixes Chromium/Electron leaks, AV1/Vulkan, ACM/Vari-Bright. *Cons*: full suite adds background bloat (use Minimal Install); rare OEM sleep quirks. *Rollback*: Device Manager → Roll Back Driver.
- **Disable HVCI / VBS (Windows)**: *Pros*: reclaims 5%–10% CPU/RAM virtualization overhead. *Cons*: lowers kernel driver isolation; triggers dismissible Windows Security badge. *Rollback*: re-enable in Core Isolation + reboot.
- **Uninstalled App User Data**: *Pros*: frees 5–15+ GB. *Cons*: removes local unsynced history; verify sibling CLI tools (e.g. `.lark-cli`, global `npm`) are untouched. *Rollback*: Recycle Bin / Trash.
- **Disable Startup Apps**: *Pros*: cuts idle RAM and LUT conflicts (`f.lux` vs. ICC). *Cons*: manual launch required. *Rollback*: re-enable in Startup Apps / Login Items.
- **Move Cloud-Synced Folders (OneDrive/iCloud)**: *Pros*: stops system drive growth. *Cons*: may break Known Folder sync or fail on cloud-only placeholders. *Rollback*: restore default location.
- **Large Offline Media Caches**: *Pros*: frees 5–100 GB. *Cons*: requires re-download for offline use.

## 🔴 Red — Protected Assets (NEVER Auto-Delete or Move)
- **OS & Security Core**: `C:\Windows`, `Program Files`, `ProgramData`, `System Volume Information`, `/System`, `/usr`, active `pagefile.sys`.
- **Chat & Mail Databases**: `WeChat Files`, `xwechat_files`, `Tencent Files`, `~/Library/Group Containers` chat stores, Outlook/Thunderbird profiles.
- **Knowledge & Code Assets**: Obsidian vaults, active `.git` repositories, `.ssh` / `.gnupg` keys, Keychains.
- **Agent & CLI Configs**: `.claude`, `.gemini`, `.codex`, `.lark-cli`, global `npm`/`pip`/`uv` binaries.
- **Active App Roots & `PATH` Dirs**: Any folder in `PATH` or containing running app binaries. Never auto-empty Recycle Bin / Trash.
