# PC Health & Performance Optimizer (Agent Skill)

一个面向 **AI Agent（Antigravity / Claude Code / Codex / Cursor 等）** 的开源电脑全面体检与性能优化 Skill。

遵循 **「100% 只读先行 → 硬件诚实画像 → 三色安全护栏（黄灯强制列优缺点与回退方案）→ 文字 + 交互式 HTML 双端交付」** 的设计哲学，不止清理磁盘垃圾，而是覆盖 **硬件天花板诊断、存储清理、内存与自启、显卡驱动与屏幕调色、电池与散热保养、长效缓存自动分流** 全链路。

---

## 核心特性

1. **硬件全景与诚实边界（先看底牌，再谈优化）**
   - 自动采集 CPU、GPU（含驱动版本与发布日期）、内存（含通道数与是否板载不可升级）、SSD 健康与剩余空间警戒线（`<15%`）、电池设计容量与当前健康度、屏幕 EDID 面板/刷新率/ICC/ACM 状态。
   - 明确列出本机 **核心优势** 与 **物理天花板**，避免无意义的玄学优化。
2. **三色安全分级护栏（防误删、高透明）**
   - 🟢 **绿灯（零风险直接做）**：纯缓存、临时文件、经程序校验 `0` 文件的纯空目录、已完成软件的安装包残留、安全环境变量缓存分流。
   - 🟡 **黄灯（需人工确认 + 强制列优缺点）**：显卡驱动更新、关闭内存完整性（HVCI）、清理卸载残留、禁用自启软件、媒体缓存等——每一项必须明确展示 **✅ 优点 / ⚠️ 缺点与风险 / ↩️ 回退方案**。
   - 🔴 **红灯（绝对保护红线）**：系统核心、微信等聊天数据库（`xwechat_files`）、Obsidian 知识库、独立 CLI 凭据（`.lark-cli` / `.claude` / `.gemini`）、已安装软件根目录与 `PATH` 路径。
3. **双端交付：高密度文字稿 + 交互式 HTML 仪表盘**
   - 零外部依赖（纯 Python 标准库），运行 `scan_system.py` + `build_report.py` 即可生成：
     - `pc_health_report.md`：结构化 Markdown 体检报告
     - `pc_health_report.html`：单文件离线可打开的交互式可视化仪表盘（动态 SVG 健康分环、磁盘/内存柱状图、三色筛选标签、黄灯优缺点对比卡片、一键复制命令、勾选实时预估释放空间与预期提分）

---

## 目录结构

```text
pc-health-optimizer/
├── SKILL.md                         # Agent 执行规范、触发条件与硬性护栏
├── scripts/
│   ├── scan_system.py               # 100% 只读系统扫描器（Windows / macOS，零依赖）
│   └── build_report.py              # Markdown + 交互式 HTML 双端报告生成器
└── references/
    ├── safety-guardrails.md         # 绿/黄/红三色分级规则与防数据丢失红线
    └── platform-playbooks.md        # Windows / macOS 深度调优手册
```

---

## 安装与使用

### 1. 作为 Agent Skill 安装
将本仓库克隆到你的 Agent Skills 目录（如 `~/.agents/skills/pc-health-optimizer` 或 `~/.claude/skills/pc-health-optimizer`）：

```bash
git clone https://github.com/tom61-bl/pc-health-optimizer.git ~/.agents/skills/pc-health-optimizer
```

随后在支持的 AI Agent 中直接对话触发：
> “帮我给这台电脑做一次全面体检和性能优化，生成文字和 HTML 报告”

### 2. 独立命令行运行（纯只读）

```bash
python scripts/scan_system.py --out scan_data.json
python scripts/build_report.py --input scan_data.json --md pc_health_report.md --html pc_health_report.html
```

---

## 安全声明

* 扫描脚本 `scan_system.py` **100% 只读**，不会修改、移动或删除任何文件、注册表或系统服务。
* 任何删除或系统配置变更都必须由用户在审阅报告后手动确认执行。

## License

MIT License
