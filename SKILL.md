---
name: pc-health-optimizer
description: Cross-platform read-only PC/Mac/Linux hardware checkup, storage cleanup, and performance optimization with Green/Yellow/Red safety guardrails, mandatory Pros/Cons/Rollback for risky tweaks, and dual Markdown + interactive HTML dashboard delivery. Trigger when the user asks for "电脑体检", "全面优化", "清理垃圾", "释放内存/C盘", "保养电池/屏幕", "PC health checkup", or "optimize storage and performance".
---

# PC Health & Performance Optimizer

Run a **100% read-only**, evidence-driven system checkup and deliver both a structured **Markdown report** and an **interactive HTML dashboard** before modifying anything on the user's machine.

## Iron Rules

1. **Read-Only First**: Phases 1–3 execute ONLY read-only inspection. Never delete, move, disable, or modify files, registry keys, or services until the user explicitly approves specific items.
2. **Hardware Honesty**: Open with exact detected specs and **Strengths vs. Physical Ceilings** (soldered RAM, iGPU vs. dGPU, `<15%` SSD free-space zone, battery wear, display panel) so optimization targets real bottlenecks.
3. **Three-Tier Guardrails**: Tag every action `🟢 Green` (safe/reversible), `🟡 Yellow` (explicit consent + mandatory **Pros / Cons / Rollback**), or `🔴 Red` (protected — never auto-touch). See [`references/safety-guardrails.md`](references/safety-guardrails.md).
4. **Empirical Proof**: Verify file counts (`file_count == 0` before deleting "empty" dirs), Defender mode, and Before vs. After metrics programmatically—never guess.

## Workflow

### Phase 1: Read-Only Scan
```bash
python "<skill_dir>/scripts/scan_system.py" --out "<output_dir>/scan_data.json"
```
Optional flags: `--sanitize` (redact hostname/user path), `--fast` (skip deep directory walks). For manual deep checks not automated by the scanner (e.g., `nvidia-smi`, `powercfg /a`, macOS `trash`/AlDente), consult [`references/platform-playbooks.md`](references/platform-playbooks.md).

### Phase 2: Review & Enrich Plan
Inspect `scan_data.json` (`diagnosis.green`, `diagnosis.yellow`, `diagnosis.red`). Add any platform-specific findings while ensuring every `yellow` entry includes `pros`, `cons`, and `rollback`, and no `red` protected path enters `green`.

### Phase 3: Build Dual Deliverables
```bash
python "<skill_dir>/scripts/build_report.py" \
  --input "<output_dir>/scan_data.json" \
  --md "<output_dir>/pc_health_report.md" \
  --html "<output_dir>/pc_health_report.html" \
  --lang zh   # or en
```
Deliver in chat: (1) concise Hardware Portrait + Green/Yellow/Red summary, (2) clickable link to `pc_health_report.html`, and (3) ask which `🟢 Green` / `🟡 Yellow` items the user approves.

### Phase 4: Approved Execution & Verification
Execute ONLY user-approved items:
- Prefer Recycle Bin / Trash over permanent deletion; verify `file_count == 0` before removing empty dirs.
- Never overwrite existing files on move; never relocate active `PATH` or installed app roots.
- Re-measure Before vs. After (Free RAM, Free Disk GB, Driver Version, Protected Assets Intact).
