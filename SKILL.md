---
name: pc-health-optimizer
description: Comprehensive PC/Mac hardware checkup, storage cleanup, and performance optimization with strict read-only scanning, Green/Yellow/Red safety guardrails, explicit pros/cons for risky tweaks, and dual Markdown + interactive HTML dashboard delivery. Trigger when the user asks for "电脑体检", "全面优化", "清理垃圾", "释放内存/C盘", "保养电池/屏幕", "PC health checkup", or "optimize storage and performance".
---

# PC Health & Performance Optimizer

Run a **read-only**, evidence-driven full-system checkup and deliver both a structured **Markdown report** and an **interactive HTML dashboard** before making any change to the user's machine.

## Core Iron Rules

1. **Read-Only First**: During Phase 1–3, execute ONLY read-only inspection commands. Never delete, move, disable, or modify files, registry keys, or services until the user explicitly approves specific items.
2. **Hardware Honesty First**: Always open with the exact detected machine configuration and an honest **Strengths vs. Physical Ceilings** breakdown (e.g., soldered RAM, iGPU vs. dGPU, SSD free-space drop-off zone, battery wear, display panel quality) so optimization targets real bottlenecks rather than placebo tweaks.
3. **Three-Tier Traffic Light Classification**: Every finding and optimization MUST be tagged:
   - `🟢 Green (Safe)`: Pure caches, temp files, verified `0`-file empty folders, completed `.exe`/`.dmg` installers, safe env-var cache routing. Reversible or zero-impact.
   - `🟡 Yellow (Approval Required + Pros & Cons)`: Requires explicit user consent. **MUST list exact Pros, Cons/Risks, and Rollback path** (e.g., GPU driver updates, disabling HVCI/VBS, removing uninstalled app user data, disabling startup apps, moving OneDrive folders, deleting large media caches).
   - `🔴 Red (Protected / Never Auto-Touch)`: System files, active app binaries/PATH roots, chat databases (`xwechat_files`, `WeChat Files`), knowledge vaults (Obsidian), CLI configs (`.lark-cli`, `.ssh`, `.claude`, `.gemini`), active cache targets.
4. **Empirical Verification**: Never guess file counts, Defender status, or whether a folder is empty. Verify before proposing and verify again after executing approved changes.

## Workflow

### Phase 1: Read-Only Full System Scan
Run the bundled read-only scanner script to capture real hardware and OS telemetry into a JSON file:

```bash
python "<skill_dir>/scripts/scan_system.py" --out "<output_dir>/scan_data.json"
```

If platform-specific deep inspection is needed (e.g., Windows battery report, EDID panel ID, `StartupApproved`, HVCI, `Get-MpComputerStatus`, C/D top folders), consult [`references/platform-playbooks.md`](references/platform-playbooks.md).

**Completion criterion**: `scan_data.json` exists and contains verified CPU, GPU (driver version/date), RAM (capacity/slots/used%), Storage (health/free%/top consumers), Battery (design vs. full charge), Display (panel/resolution/refresh/ICC/ACM), Startup/Security, and Dev Cache paths.

### Phase 2: Classify Findings & Build Optimization Plan
Consult [`references/safety-guardrails.md`](references/safety-guardrails.md) to classify every discovered item into `🟢 Green`, `🟡 Yellow`, or `🔴 Red`, and enrich `scan_data.json` (or pass an enriched `report_data.json`) with:
1. **Hardware Portrait**: Exact model, CPU, GPU, RAM, SSD, Battery, Display, plus honest **Pros & Cons** and overall **Health Score (0–100)**.
2. **6-Dimension Diagnosis**:
   - Storage & Junk Cleanup
   - Memory & Startup / Background Load
   - GPU & Display Tuning (driver age, minimal install, Vari-Bright, ICC vs. f.lux, ACM)
   - Battery & Thermal Longevity (80% charge cap, S0 standby, repaste/dusting age)
   - System & Security Settings (HVCI/VBS, AV passive-mode check, power mode, Storage Sense)
   - Long-Term Automation (default folders, browser/pip/uv/npm/HF/Ollama cache routing, Cloud Drive offload rules)
3. **Mandatory Pros & Cons for Every `🟡 Yellow` Item**: Explain what it is, what you gain, what could break or change, and how to roll back.

### Phase 3: Generate Dual Deliverables (Text + Interactive HTML)
Run the report generator to produce BOTH deliverables from the enriched JSON:

```bash
python "<skill_dir>/scripts/build_report.py" --input "<output_dir>/report_data.json" --md "<output_dir>/pc_health_report.md" --html "<output_dir>/pc_health_report.html"
```

Present to the user:
1. A concise, high-density **Markdown summary** directly in chat (or link to `pc_health_report.md`), starting with the **Hardware Portrait (Pros & Cons)** and the **Green / Yellow / Red** action table.
2. A clickable link to the **interactive HTML dashboard** (`pc_health_report.html`) and invite the user to open it in their browser.
3. Ask the user to confirm which `🟢 Green` and `🟡 Yellow` items they want executed.

**Completion criterion**: Both `.md` and `.html` reports are generated, verified non-empty, and reflect real scanned numbers.

### Phase 4: Safe Execution & Post-Verification (Only After User Approval)
Execute ONLY the items the user explicitly approves:
- Prefer **Recycle Bin / Trash** over permanent delete when feasible; never delete a directory claimed "empty" without programmatically verifying `file_count == 0`.
- When moving files, never overwrite existing files (auto-suffix duplicates) and never move active installed app roots or `PATH` directories.
- After execution, re-measure **Before vs. After** metrics (Free RAM, Free C/D GB, Driver Version, Protected Assets Intact) and report verified proof.
