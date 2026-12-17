# Safety Guardrails & Three-Tier Classification

Every file, folder, startup entry, driver, or system setting discovered during a checkup MUST be assigned one of three tiers before presentation.

## 🟢 Green — Safe to Clean or Optimize (Zero/Reversible Risk)

Criteria: Regenerated automatically by OS/apps, strictly verified empty, or pure installer leftovers for already-installed/obsolete apps.

- **Pure caches**: Browser disk/code/GPU/shader caches (`Cache`, `Code Cache`, `GPUCache`, `ShaderCache`, `Service Worker\CacheStorage`) — NEVER delete `Bookmarks`, `Login Data`, `Cookies`, `Extensions`, `Local Storage`.
- **App updater staging/rollback folders**: `*-updater` folders in `AppData\Local`, orphaned Electron `.i-*` / `.b-*` update staging dirs (verify app is not running and main app dir works).
- **Temp & driver extraction leftovers**: `C:\AMD`, `D:\MyDrivers`, `%LOCALAPPDATA%\Temp`, Office lock/temp files (`~$*.docx`, `~WRL*.tmp`).
- **Strictly empty directories**: ONLY after programmatic verification that recursive file count is strictly `0`.
- **Completed installers**: `.exe` / `.msi` / `.dmg` installers in Downloads for software already installed or confirmed unused.
- **Non-destructive cache routing**: Setting user environment variables (`PIP_CACHE_DIR`, `UV_CACHE_DIR`, `npm_config_cache`, `HF_HOME`, `OLLAMA_MODELS`) and `--disk-cache-dir` on browser shortcuts.

## 🟡 Yellow — Requires Explicit User Approval + Mandatory Pros & Cons

For EVERY Yellow item, you MUST present: **(1) What it is & exact path/size, (2) Pros (benefit), (3) Cons / Risks, (4) Rollback / Undo method.**

- **GPU Driver Update (e.g., 2+ year old OEM driver → WHQL Recommended)**:
  - *Pros*: Fixes Chromium/Electron hardware-acceleration crashes & memory leaks, improves Vulkan/DirectML/AV1 decode, unlocks modern OS color management (ACM) and Vari-Bright control.
  - *Cons*: Full install adds 150–250MB background bloat (mitigate via **Minimal Install**); rare laptop OEM sleep/wake quirks.
  - *Rollback*: Device Manager → Display Adapters → Roll Back Driver.
- **Disabling HVCI / Memory Integrity (VBS)**:
  - *Pros*: Reclaims 5%–10% CPU responsiveness and memory virtualization overhead on 16GB/high-concurrency machines.
  - *Cons*: Reduces kernel-level isolation against unsigned/malicious drivers; Windows Security shows a standard yellow warning (dismissible). Safe if keeping reputable real-time AV and avoiding untrusted cracked software.
  - *Rollback*: Re-enable toggle in Windows Security → Core Isolation → Reboot.
- **Removing Uninstalled App User Data (e.g., `LarkShell`, `Citro Labs`, `DingTalk`)**:
  - *Pros*: Often frees 5–15+ GB immediately on C:.
  - *Cons*: Permanently deletes local chat history/cache if not cloud-synced. Always verify sibling CLI tools (e.g., `.lark-cli` + `npm\lark-cli`) are separate before touching desktop client data!
- **Disabling Startup Apps (`DoubaoWork`, `f.lux`, Cloud Drives, `Spotify`, `Edge`)**:
  - *Pros*: Cuts idle RAM by 2–4+ GB and removes LUT conflicts (e.g., `f.lux` overriding factory ICC calibration).
  - *Cons*: App won't auto-launch at login; must be opened manually when needed.
- **Moving OneDrive-bound Known Folders (`Documents`, `Pictures`)**:
  - *Pros*: Stops C: growth and unifies user data on D:.
  - *Cons*: Breaks OneDrive Known Folder Move sync for that folder; cloud-only placeholder files may fail to move (`robocopy exit=9`) and must be audited individually.
- **Large Media / Offline Caches (Bilibili offline videos, Spotify cache, old `.apk`/`.zip`)**:
  - *Pros*: Frees 5–100 GB quickly.
  - *Cons*: Must re-download if needed offline later.

## 🔴 Red — Protected Assets (NEVER Delete or Auto-Move)

- **OS & Security Core**: `C:\Windows`, `Program Files`, `ProgramData`, `System Volume Information`, active `pagefile.sys`.
- **Chat & Personal Databases**: `xwechat_files`, `WeChat Files`, `Tencent Files`, Thunderbird/Outlook mail stores.
- **Knowledge Vaults & Personal Work**: Obsidian vaults (e.g., `D:\书房`), active Git repos (moving breaks IDE/agent paths unless user requests), SSH/GPG keys (`.ssh`).
- **Agent / CLI Tooling & Configs**: `.lark-cli`, `.claude`, `.gemini`, `.codex`, `npm` global binaries (`AppData\Roaming\npm`), active `D:\cache` directories.
- **Installed App Roots & PATH Directories**: Any folder referenced in `PATH` (`node`, `git`, `python`, `uv`) or containing running app binaries (`迁移APP`, `Tools`, `clash`, or apps installed directly on Desktop such as `Tabbit`, `WorkBuddy`, `TRAE`, `Telegram`, `WeMeet`). If cluttering Desktop, hide attribute (`+H`) rather than moving!
- **Recycle Bin**: Never auto-empty without explicit user confirmation.
