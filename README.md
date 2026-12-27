<div align="center">

# PC Health & Performance Optimizer

**Cross-platform, 100% read-only PC / Mac / Linux health checkup & performance optimization Agent Skill**  
*Hardware honesty first · Three-tier safety guardrails · Dual Markdown + interactive HTML dashboard*

[![CI](https://github.com/tom61-bl/pc-health-optimizer/actions/workflows/ci.yml/badge.svg)](https://github.com/tom61-bl/pc-health-optimizer/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero%20(stdlib%20only)-10b981.svg)](#architecture)
[![Read-Only Verified](https://img.shields.io/badge/scanner-100%25%20read--only%20(AST%20verified)-2563eb.svg)](#safety-guardrail-matrix)
[![License: MIT](https://img.shields.io/badge/license-MIT-slate.svg)](LICENSE)

[**English**](#english) · [**中文文档**](#中文文档) · [**Sample Report**](examples/sample_report.md)

<br>

<img src="docs/assets/preview-report.png" alt="PC Health & Performance Optimizer Interactive HTML Dashboard" width="920" />

</div>

---

<a id="english"></a>

## Why `pc-health-optimizer`?

Most "PC cleaner" scripts and ad-hoc AI prompts blindly run `rm -rf`, delete app data, or recommend placebo registry tweaks without understanding your hardware limits.

**`pc-health-optimizer`** flips the script with an **evidence-first, strictly read-only workflow**:

1. **100% Read-Only Scan First (AST-Verified)**: `scripts/scan_system.py` never deletes, moves, or modifies user files, registry keys, or services. Every commit is verified by an AST static-analysis test in CI.
2. **Hardware Honesty Before Tuning**: Opens with your exact machine portrait and **Core Strengths vs. Physical Ceilings** (soldered RAM, iGPU vs. dGPU, `<15%` NVMe SLC cache drop-off zone, battery wear, display panel & ACM/ICC status).
3. **Three-Tier Traffic Light Guardrails**: Every finding is classified into **🟢 Safe**, **🟡 Approval Required** (with mandatory **Pros / Risks / Rollback**), or **🔴 Protected Vault**.
4. **Dual Deliverables, Zero Dependencies**: Pure Python standard library (`>=3.10`) generates both a structured **Markdown report** and a single-file, offline-ready, **interactive HTML dashboard** with live score projection, Light/Dark mode, search/filter, and 1-click command copy.

---

## Safety Guardrail Matrix

| Tier | Policy | Examples | Machine Enforcement |
| :--- | :--- | :--- | :--- |
| **🟢 Green (Safe)** | Reversible / zero-impact caches & env routing | OS Temp, GPU extraction leftovers (`C:\AMD`), `pip`/`uv`/Homebrew caches, Win11 ACM toggle, cache env-var routing | `is_protected_path()` blocks any Red-zone path from entering Green |
| **🟡 Yellow (Approval)** | Requires explicit user consent + mandatory **Pros / Risks / Rollback** | Aged GPU driver updates, HVCI/VBS toggle, `f.lux` ICC conflict, 80% battery charge cap, large app/media profiles | `pytest` asserts every Yellow item includes non-empty `pros`, `cons`, `rollback` |
| **🔴 Red (Protected)** | **Never auto-delete or move** | OS core (`C:\Windows`, `/System`), chat DBs (`WeChat Files`, `xwechat_files`, `Group Containers`), `.ssh`, `.git`, Obsidian vaults, `.claude`/`.gemini`/`.codex`/`.lark-cli` | Enforced via `PROTECTED_PATH_PATTERNS` + CI guardrail tests |

---

## 1-Command Install (Agent Skill)

### Antigravity / Universal Agent Skills (`~/.agents/skills`)
```bash
git clone https://github.com/tom61-bl/pc-health-optimizer.git ~/.agents/skills/pc-health-optimizer
```

### Claude Code (`~/.claude/skills`)
```bash
git clone https://github.com/tom61-bl/pc-health-optimizer.git ~/.claude/skills/pc-health-optimizer
```

### Cursor (`~/.cursor/skills`)
```bash
git clone https://github.com/tom61-bl/pc-health-optimizer.git ~/.cursor/skills/pc-health-optimizer
```

Then simply ask your AI Agent:
> *"Run a full PC health checkup and generate both Markdown and interactive HTML reports."*  
> *"帮我给这台电脑做一次全面体检和性能优化，生成文字和 HTML 报告"*

---

## Standalone CLI Quick Start

Zero `pip install` needed — runs on stock Python 3.10+ across **Windows, macOS, and Linux**:

```bash
# 1. Run 100% read-only system scan (add --sanitize to redact hostname & user paths)
python scripts/scan_system.py --out scan_data.json --sanitize

# 2. Build both Markdown and interactive HTML reports (--lang en or zh)
python scripts/build_report.py \
  --input scan_data.json \
  --md pc_health_report.md \
  --html pc_health_report.html \
  --lang en
```

> **Tip**: Pass `--fast` to `scan_system.py` to skip deep directory walks when you only want instant hardware/OS telemetry.

---

## Architecture & Performance

```text
pc-health-optimizer/
├── SKILL.md                         # Lean Agent execution protocol & iron rules
├── scripts/
│   ├── scan_system.py               # 100% read-only cross-platform scanner (Win/macOS/Linux, stdlib only)
│   └── build_report.py              # XSS-safe Markdown + interactive HTML dashboard generator (EN/ZH)
├── references/
│   ├── safety-guardrails.md         # Green / Yellow / Red classification rules
│   └── platform-playbooks.md        # Supplemental manual checks beyond automated scanning
├── tests/
│   ├── test_guardrails.py           # AST read-only check, protected-path & Yellow schema tests
│   └── test_parsers_and_reports.py  # Cross-platform parser, scoring, PII sanitization & XSS tests
└── examples/
    ├── sample_scan.json             # Sanitized sample telemetry
    ├── sample_report.md             # Generated Markdown sample
    └── sample_report.html           # Generated interactive HTML sample
```

- **3x+ Faster Windows Scans**: Consolidates 3 separate PowerShell/CIM processes into **1 single invocation**, runs `powercfg /batteryreport` concurrently, and replaces `os.walk` + `os.path.getsize` with parallel, time-bounded `os.scandir()` (cutting full scans from `>45s` down to `~12–15s`).
- **Cross-Platform CI**: Verified via GitHub Actions on `ubuntu-latest` and `windows-latest` (Python 3.11 & 3.12, plus mocked macOS `vm_stat` unit tests) with `ruff` lint/format checks and 27 automated `pytest` tests.

---

<a id="中文文档"></a>

## 中文文档

**`pc-health-optimizer`** 是一个面向 **Antigravity / Claude Code / Cursor / Codex** 等 AI Agent 的开源跨平台（Windows / macOS / Linux）电脑全面体检与性能优化 Skill。

### 核心设计哲学

1. **100% 只读先行（CI 静态 AST 校验）**：扫描阶段绝不删除、移动或修改任何文件、注册表或系统服务，所有破坏性 API 调用均由 `pytest` AST 护栏自动拦截。
2. **先看硬件底牌，再谈性能优化**：明确输出本机 **核心优势** 与 **物理天花板**（如 16GB 板载内存不可升级、无独显、C 盘 `<15%` SSD 掉速警戒线、电池健康度、高分高刷屏与 ACM/ICC 状态），拒绝无意义的玄学优化。
3. **三色安全护栏（绿 / 黄 / 红）**：
   - 🟢 **绿灯（零风险直接做）**：纯临时文件、显卡解压残留、`pip`/`uv`/Homebrew 缓存、安全环境变量分流、Win11 ACM 开关。
   - 🟡 **黄灯（人工确认 + 强制列优缺点与回退方案）**：老旧显卡驱动升级、关闭 HVCI 内存完整性、禁用与 ICC 冲突的 `f.lux`、开启 80% 电池充电上限、大体积应用缓存核查。
   - 🔴 **红灯（机器护栏强保护，严禁自动触碰）**：系统核心目录、微信聊天数据库（`WeChat Files` / `xwechat_files`）、Obsidian 知识库、`.git` / `.ssh`、以及 `.claude` / `.gemini` / `.codex` / `.lark-cli` 等 Agent 配置。
4. **零依赖双端交付**：纯 Python 标准库一键生成结构化 **Markdown 报告** + 单文件离线可打开的 **交互式 HTML 仪表盘**（动态 SVG 健康分环、五维子分条、磁盘 15% 警戒线、深浅色主题切换、搜索/筛选、勾选实时预估释放空间与提分、一键复制已选命令）。

### 快速使用（中文报告）

```bash
# 1. 一键安装到 Agent Skills 目录
git clone https://github.com/tom61-bl/pc-health-optimizer.git ~/.agents/skills/pc-health-optimizer

# 2. 独立命令行运行（支持 --sanitize 脱敏与 --lang zh 中文报告）
python scripts/scan_system.py --out scan_data.json --sanitize
python scripts/build_report.py --input scan_data.json --md pc_health_report.md --html pc_health_report.html --lang zh
```

---

## License

[MIT License](LICENSE)
