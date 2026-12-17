#!/usr/bin/env python3
"""
PC Health & Performance Optimizer — Dual Report Builder (Markdown + Interactive HTML).
Pure Python standard library.
"""

import argparse
import html
import json
from pathlib import Path


def esc(val) -> str:
    return html.escape(str(val if val is not None else ""))


def build_markdown(d: dict) -> str:
    meta = d.get("meta", {})
    hw = d.get("hardware", {})
    mem = d.get("memory", {})
    drives = d.get("drives", [])
    bat = d.get("battery", {})
    disp = d.get("display", {})
    sec = d.get("security", {})
    diag = d.get("diagnosis", {})

    bat_md = (
        f"健康度 **{bat.get('health_pct')}%**（{bat.get('full_charge_mwh')} / {bat.get('design_mwh')} mWh，当前 {bat.get('charge_pct')}%）"
        if bat.get("present")
        else "无电池/台式机"
    )
    acm_md = "已开" if disp.get("acm_enabled") else "未开"

    lines = [
        f"# 电脑全面体检与性能优化报告 — {hw.get('model', 'PC')}",
        "",
        f"> 扫描时间：`{meta.get('scanned_at', '')}` | 主机：`{meta.get('hostname', '')}` | 系统：`{hw.get('os', '')}` | **综合健康分：`{diag.get('health_score', 0)} / 100`**",
        "",
        "---",
        "",
        "## 一、硬件配置全景与优缺点",
        "",
        "| 维度 | 本机实测配置 |",
        "| :--- | :--- |",
        f"| **CPU** | {hw.get('cpu', '')}（{hw.get('cpu_cores', '')}核{hw.get('cpu_threads', '')}线程） |",
        f"| **显卡（GPU）** | {hw.get('gpu_name', '')}（驱动 `{hw.get('gpu_driver_version', '')}`，日期 `{hw.get('gpu_driver_date', '')}`） |",
        f"| **内存（RAM）** | {hw.get('ram_spec', '')}（当前已用 **{mem.get('used_pct', 0)}%**，可用 {mem.get('free_gb', 0)} GB） |",
        f"| **硬盘** | {hw.get('disk_model', '')}（状态：{hw.get('disk_health', '')}） |",
        f"| **电池** | {bat_md} |",
        f"| **屏幕** | {disp.get('panel') or '内置屏'}（{disp.get('resolution', '')} @ {disp.get('refresh_hz', '')}Hz，{disp.get('scale_pct', '')}% 缩放，ICC：`{disp.get('icc_profile', '默认')}`，ACM：`{acm_md}`） |",
        "",
        "### 核心优势",
    ]
    for p in diag.get("hardware_pros", []):
        lines.append(f"- ✅ {p}")
    lines += ["", "### 物理短板与瓶颈"]
    for c in diag.get("hardware_cons", []):
        lines.append(f"- ⚠️ {c}")

    lines += ["", "---", "", "## 二、存储与资源现状", "", "| 盘符 | 已用 / 总容量 | 剩余空间 | 剩余比例 |", "| :--- | :--- | :--- | :--- |"]
    for dr in drives:
        flag = "🔴" if dr["free_pct"] < 15 else ("🟡" if dr["free_pct"] < 20 else "🟢")
        lines.append(f"| `{dr['letter']}` {dr['label']} | {dr['used_gb']} / {dr['total_gb']} GB | **{dr['free_gb']} GB** | {flag} {dr['free_pct']}% |")

    lines += ["", "---", "", "## 三、三色安全分级优化清单", ""]

    lines += ["### 🟢 绿灯：零风险可直接执行", ""]
    if diag.get("green"):
        for item in diag["green"]:
            lines.append(f"- **{item['title']}**（{item['category']}，预计释放 `{item['size_gb']} GB` / 提分 `+{item['score_gain']}`）")
            lines.append(f"  - 路径/位置：`{item['path']}`")
            lines.append(f"  - 说明：{item['summary']}")
            lines.append(f"  - 命令：`{item['command']}`")
    else:
        lines.append("- 🎉 当前无明显绿灯残留项。")

    lines += ["", "### 🟡 黄灯：需你确认后执行（附优缺点与回退方案）", ""]
    if diag.get("yellow"):
        for item in diag["yellow"]:
            lines.append(f"- **{item['title']}**（{item['category']}，提分 `+{item['score_gain']}`）")
            lines.append(f"  - 位置：`{item['path']}`")
            lines.append(f"  - **优点**：{item['pros']}")
            lines.append(f"  - **缺点/风险**：{item['cons']}")
            lines.append(f"  - **回退方案**：{item['rollback']}")
    else:
        lines.append("- 🎉 当前无待决黄灯项。")

    lines += ["", "### 🔴 红灯：核心数据与系统红线（严禁自动删除/移动）", ""]
    for item in diag.get("red", []):
        lines.append(f"- 🔒 **{item['title']}**：{item['reason']}")

    lines += [
        "",
        "---",
        "",
        "## 四、长效省心保养建议",
        "1. **电池与散热**：长期插电开启 80% 充电上限；使用满 3 年以上建议清灰并更换相变硅脂（如 PTM7950）。",
        "2. **Agent 运行架构**：16GB 不可升级内存机型，坚持「云端 API 大脑 + 本机轻量执行」，不强行本地跑 7B+ 大模型。",
        "3. **自动分流**：个人目录与开发缓存全部落 D 盘，开启 Windows 存储感知每 30 天自动清理临时文件。",
    ]
    return "\n".join(lines) + "\n"


def build_html(d: dict) -> str:
    meta = d.get("meta", {})
    hw = d.get("hardware", {})
    mem = d.get("memory", {})
    drives = d.get("drives", [])
    bat = d.get("battery", {})
    disp = d.get("display", {})
    diag = d.get("diagnosis", {})
    score = diag.get("health_score", 0)
    sub = diag.get("subscores", {})
    data_json = json.dumps(d, ensure_ascii=False).replace("</", "<\\/")

    score_color = "#10b981" if score >= 85 else ("#f59e0b" if score >= 65 else "#ef4444")
    circ = 2 * 3.14159 * 54
    dash_offset = round(circ * (1 - score / 100), 1)
    bat_val_html = f"{bat.get('health_pct')}% 健康度" if bat.get("present") else "无电池"
    bat_plug_txt = "插电" if bat.get("plugged_in") else "电池"
    bat_sub_html = (
        f"{bat.get('full_charge_mwh')} / {bat.get('design_mwh')} mWh · 当前 {bat.get('charge_pct')}% ({bat_plug_txt})"
        if bat.get("present")
        else "台式机供电"
    )
    pros_html = "".join(f"<li>{esc(p)}</li>" for p in diag.get("hardware_pros", []))
    cons_html = "".join(f"<li>{esc(c)}</li>" for c in diag.get("hardware_cons", []))
    score_label = "优秀状态" if score >= 85 else ("亚健康 · 可显著提速" if score >= 65 else "需立即优化")
    virt_txt = "已开启" if hw.get("virtualization") else "未开启"
    acm_txt = "已开" if disp.get("acm_enabled") else "未开"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>PC 全面体检与优化报告 — {esc(hw.get('model', 'PC'))}</title>
<style>
  :root {{
    --bg: #f6f7f9;
    --card: #ffffff;
    --ink: #0f172a;
    --muted: #64748b;
    --line: #e2e8f0;
    --green: #10b981;
    --green-bg: #ecfdf5;
    --yellow: #d97706;
    --yellow-bg: #fffbeb;
    --red: #dc2626;
    --red-bg: #fef2f2;
    --accent: #2563eb;
    --radius: 14px;
    --shadow: 0 2px 12px rgba(15, 23, 42, 0.05);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
    background: var(--bg);
    color: var(--ink);
    line-height: 1.6;
  }}
  .wrap {{ max-width: 1120px; margin: 0 auto; padding: 28px 20px 64px; }}
  .hero {{
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
    color: #fff;
    border-radius: 20px;
    padding: 28px 32px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 24px;
    flex-wrap: wrap;
    box-shadow: 0 12px 32px rgba(15, 23, 42, 0.16);
  }}
  .hero h1 {{ margin: 0 0 6px; font-size: 26px; letter-spacing: -0.02em; }}
  .hero .sub {{ color: #94a3b8; font-size: 13px; }}
  .pill-row {{ display: flex; gap: 8px; flex-wrap: wrap; margin-top: 14px; }}
  .pill {{ background: rgba(255,255,255,0.1); padding: 4px 10px; border-radius: 999px; font-size: 12px; color: #e2e8f0; }}
  .gauge-box {{ display: flex; align-items: center; gap: 18px; background: rgba(255,255,255,0.06); padding: 14px 20px; border-radius: 16px; }}
  .gauge-meta {{ font-size: 13px; color: #cbd5e1; }}
  .gauge-meta strong {{ color: #fff; font-size: 18px; display: block; }}
  h2 {{ font-size: 18px; margin: 28px 0 14px; display: flex; align-items: center; gap: 8px; }}
  .grid-3 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); padding: 18px 20px; box-shadow: var(--shadow); }}
  .hw-label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
  .hw-val {{ font-size: 15px; font-weight: 600; margin-top: 4px; word-break: break-word; }}
  .hw-sub {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}
  .pro-list, .con-list {{ margin: 8px 0 0; padding-left: 18px; font-size: 14px; }}
  .pro-list li {{ margin-bottom: 6px; }}
  .con-list li {{ margin-bottom: 6px; }}
  .bar-row {{ margin-bottom: 14px; }}
  .bar-head {{ display: flex; justify-content: space-between; font-size: 13px; margin-bottom: 5px; }}
  .bar-track {{ height: 10px; background: #e2e8f0; border-radius: 999px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 999px; transition: width 0.4s ease; }}
  .tabs {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; align-items: center; }}
  .tab {{
    border: 1px solid var(--line);
    background: var(--card);
    padding: 8px 14px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.15s;
  }}
  .tab.active {{ background: var(--ink); color: #fff; border-color: var(--ink); }}
  .sim-bar {{
    margin-left: auto;
    background: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
    padding: 6px 14px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 600;
  }}
  .opt-card {{
    background: var(--card);
    border: 1px solid var(--line);
    border-left: 5px solid var(--green);
    border-radius: var(--radius);
    padding: 16px 18px;
    margin-bottom: 12px;
    box-shadow: var(--shadow);
  }}
  .opt-card.yellow {{ border-left-color: var(--yellow); }}
  .opt-card.red {{ border-left-color: var(--red); background: #fffafa; }}
  .opt-top {{ display: flex; align-items: flex-start; gap: 12px; justify-content: space-between; }}
  .opt-title {{ font-weight: 700; font-size: 15px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .badge {{ font-size: 11px; padding: 2px 8px; border-radius: 999px; font-weight: 600; }}
  .b-green {{ background: var(--green-bg); color: var(--green); }}
  .b-yellow {{ background: var(--yellow-bg); color: var(--yellow); }}
  .b-red {{ background: var(--red-bg); color: var(--red); }}
  .opt-path {{ font-family: ui-monospace, Consolas, monospace; font-size: 12px; color: var(--muted); margin-top: 4px; word-break: break-all; }}
  .pc-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; margin-top: 12px; }}
  .pc-box {{ padding: 10px 12px; border-radius: 10px; font-size: 13px; }}
  .pc-pro {{ background: #ecfdf5; border: 1px solid #a7f3d0; }}
  .pc-con {{ background: #fffbeb; border: 1px solid #fde68a; }}
  .pc-rb {{ background: #f8fafc; border: 1px solid #e2e8f0; }}
  .cmd-box {{
    margin-top: 12px;
    background: #0f172a;
    color: #e2e8f0;
    padding: 10px 12px;
    border-radius: 10px;
    font-family: ui-monospace, Consolas, monospace;
    font-size: 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    overflow-x: auto;
  }}
  .copy-btn {{
    background: #334155;
    color: #fff;
    border: none;
    padding: 5px 10px;
    border-radius: 6px;
    cursor: pointer;
    font-size: 12px;
    white-space: nowrap;
  }}
  .copy-btn:hover {{ background: #475569; }}
  .chk {{ width: 18px; height: 18px; accent-color: var(--accent); cursor: pointer; margin-top: 2px; }}
  .footer {{ text-align: center; color: var(--muted); font-size: 12px; margin-top: 36px; }}
  .toast {{
    position: fixed; bottom: 24px; right: 24px;
    background: #0f172a; color: #fff; padding: 10px 16px;
    border-radius: 10px; font-size: 13px; opacity: 0; pointer-events: none;
    transition: opacity 0.2s;
  }}
  .toast.show {{ opacity: 1; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div>
      <h1>{esc(hw.get('model', 'PC'))} — 全面体检报告</h1>
      <div class="sub">{esc(hw.get('os', ''))} · 主机 {esc(meta.get('hostname', ''))} · 扫描时间 {esc(meta.get('scanned_at', ''))}</div>
      <div class="pill-row">
        <span class="pill">🔒 100% 只读扫描</span>
        <span class="pill">🛡️ 三色安全护栏</span>
        <span class="pill">⚡ 面向多 Agent 性能调优</span>
      </div>
    </div>
    <div class="gauge-box">
      <svg width="128" height="128" viewBox="0 0 128 128">
        <circle cx="64" cy="64" r="54" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="11"/>
        <circle id="gaugeRing" cx="64" cy="64" r="54" fill="none" stroke="{score_color}" stroke-width="11"
          stroke-linecap="round" stroke-dasharray="{circ:.1f}" stroke-dashoffset="{dash_offset}" transform="rotate(-90 64 64)"/>
        <text id="gaugeVal" x="64" y="68" text-anchor="middle" fill="#fff" font-size="30" font-weight="800">{score}</text>
        <text x="64" y="88" text-anchor="middle" fill="#94a3b8" font-size="11">/ 100 分</text>
      </svg>
      <div class="gauge-meta">
        <span>当前健康评估</span>
        <strong id="scoreLabel">{score_label}</strong>
        <span id="subScoreLine">存储 {sub.get('storage',{}).get('score',0)}/25 · 内存 {sub.get('memory',{}).get('score',0)}/25 · 屏幕/显卡 {sub.get('gpu_display',{}).get('score',0)}/20</span>
      </div>
    </div>
  </div>

  <h2>1. 硬件配置全景与物理边界</h2>
  <div class="grid-3">
    <div class="card"><div class="hw-label">处理器 CPU</div><div class="hw-val">{esc(hw.get('cpu'))}</div><div class="hw-sub">{esc(hw.get('cpu_cores'))} 核 {esc(hw.get('cpu_threads'))} 线程 · 虚拟化 {virt_txt}</div></div>
    <div class="card"><div class="hw-label">显卡 GPU</div><div class="hw-val">{esc(hw.get('gpu_name'))}</div><div class="hw-sub">驱动 {esc(hw.get('gpu_driver_version'))}（{esc(hw.get('gpu_driver_date'))}）</div></div>
    <div class="card"><div class="hw-label">内存 RAM</div><div class="hw-val">{esc(hw.get('ram_spec'))}</div><div class="hw-sub">当前占用 {mem.get('used_pct',0)}%（可用 {mem.get('free_gb',0)} GB）</div></div>
    <div class="card"><div class="hw-label">固态硬盘 SSD</div><div class="hw-val">{esc(hw.get('disk_model'))}</div><div class="hw-sub">盘体健康：{esc(hw.get('disk_health'))}</div></div>
    <div class="card"><div class="hw-label">电池健康</div><div class="hw-val">{esc(bat_val_html)}</div><div class="hw-sub">{esc(bat_sub_html)}</div></div>
    <div class="card"><div class="hw-label">屏幕面板</div><div class="hw-val">{esc(disp.get('panel') or '内置显示器')}</div><div class="hw-sub">{esc(disp.get('resolution'))} @ {esc(disp.get('refresh_hz'))}Hz · {esc(disp.get('scale_pct'))}% 缩放 · ACM {acm_txt}</div></div>
  </div>

  <div class="grid-2" style="margin-top:14px;">
    <div class="card" style="border-top:4px solid var(--green);">
      <strong>✅ 核心优势（发挥长板）</strong>
      <ul class="pro-list">{pros_html}</ul>
    </div>
    <div class="card" style="border-top:4px solid var(--yellow);">
      <strong>⚠️ 物理短板与天花板（认清边界）</strong>
      <ul class="con-list">{cons_html}</ul>
    </div>
  </div>

  <h2>2. 磁盘、内存与占用分布可视化</h2>
  <div class="grid-2">
    <div class="card">
      <strong>💾 磁盘分区健康（警戒线：剩余 &lt; 15%）</strong>
      <div id="driveBars" style="margin-top:14px;"></div>
    </div>
    <div class="card">
      <strong>🧠 当前内存占用 Top 进程（总占用 {mem.get('used_pct',0)}%）</strong>
      <div id="procBars" style="margin-top:14px;"></div>
    </div>
  </div>

  <h2>3. 三色安全分级优化中心（勾选可实时预估收益）</h2>
  <div class="tabs">
    <button class="tab active" onclick="filterTier('all', this)">全部</button>
    <button class="tab" onclick="filterTier('green', this)">🟢 绿灯 · 放心做 ({len(diag.get('green',[]))})</button>
    <button class="tab" onclick="filterTier('yellow', this)">🟡 黄灯 · 需确认 ({len(diag.get('yellow',[]))})</button>
    <button class="tab" onclick="filterTier('red', this)">🔴 红灯 · 严禁动 ({len(diag.get('red',[]))})</button>
    <div class="sim-bar" id="simBar">勾选优化项可预估：释放 0.0 GB · 预期健康分 {score}/100</div>
  </div>
  <div id="optList"></div>

  <div class="footer">Generated by pc-health-optimizer Skill · 扫描阶段全程只读，任何变更均需人工确认执行。</div>
</div>
<div class="toast" id="toast">已复制命令到剪贴板</div>

<script>
const DATA = {data_json};
const BASE_SCORE = DATA.diagnosis.health_score || 0;
const CIRC = {circ:.2f};

function renderBars() {{
  const dBox = document.getElementById('driveBars');
  dBox.innerHTML = (DATA.drives || []).map(d => {{
    const usedPct = (100 - d.free_pct).toFixed(1);
    const col = d.free_pct < 15 ? '#ef4444' : (d.free_pct < 20 ? '#f59e0b' : '#10b981');
    return `<div class="bar-row">
      <div class="bar-head"><span><strong>${{d.letter}}</strong> ${{d.label}}</span><span>剩余 <strong>${{d.free_gb}} GB</strong> (${{d.free_pct}}%) / ${{d.total_gb}} GB</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${{usedPct}}%;background:${{col}};"></div></div>
    </div>`;
  }}).join('');

  const pBox = document.getElementById('procBars');
  const procs = (DATA.memory.top_processes || []).slice(0, 6);
  const maxMb = Math.max(...procs.map(p => p.RAM_MB || 1), 500);
  pBox.innerHTML = procs.map(p => {{
    const w = Math.min(100, (p.RAM_MB / maxMb) * 100).toFixed(1);
    return `<div class="bar-row">
      <div class="bar-head"><span>${{p.Name}}</span><span><strong>${{p.RAM_MB}} MB</strong></span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${{w}}%;background:#3b82f6;"></div></div>
    </div>`;
  }}).join('');
}}

function copyCmd(btn, text) {{
  navigator.clipboard.writeText(text).then(() => {{
    const t = document.getElementById('toast');
    t.classList.add('show');
    setTimeout(() => t.classList.remove('show'), 1800);
  }});
}}

function recalc() {{
  let addScore = 0, addGb = 0;
  document.querySelectorAll('.chk:checked').forEach(el => {{
    addScore += Number(el.dataset.score || 0);
    addGb += Number(el.dataset.gb || 0);
  }});
  const nextScore = Math.min(100, BASE_SCORE + addScore);
  document.getElementById('simBar').textContent = `已选优化预估：释放 ${{addGb.toFixed(1)}} GB · 预期健康分 ${{nextScore}}/100 (+${{nextScore - BASE_SCORE}})`;
  document.getElementById('gaugeVal').textContent = nextScore;
  document.getElementById('gaugeRing').setAttribute('stroke-dashoffset', (CIRC * (1 - nextScore / 100)).toFixed(1));
}}

let currentTier = 'all';
function filterTier(tier, btn) {{
  currentTier = tier;
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  if (btn) btn.classList.add('active');
  renderOpts();
}}

function renderOpts() {{
  const box = document.getElementById('optList');
  const htmlParts = [];
  if (currentTier === 'all' || currentTier === 'green') {{
    (DATA.diagnosis.green || []).forEach(it => {{
      const cmdEsc = (it.command || '').replace(/`/g, '').replace(/'/g, "\\'");
      htmlParts.push(`<div class="opt-card green">
        <div class="opt-top">
          <div style="display:flex;gap:10px;align-items:flex-start;">
            <input type="checkbox" class="chk" data-score="${{it.score_gain||0}}" data-gb="${{it.size_gb||0}}" onchange="recalc()">
            <div>
              <div class="opt-title">${{it.title}} <span class="badge b-green">🟢 绿灯 · ${{it.category}}</span> <span class="badge b-green">+${{it.score_gain||0}}分</span></div>
              <div class="opt-path">${{it.path}}</div>
              <div style="font-size:13px;margin-top:6px;">${{it.summary}}</div>
            </div>
          </div>
        </div>
        ${{it.command ? `<div class="cmd-box"><code>${{it.command}}</code><button class="copy-btn" onclick="copyCmd(this, '${{cmdEsc}}')">复制命令</button></div>` : ''}}
      </div>`);
    }});
  }}
  if (currentTier === 'all' || currentTier === 'yellow') {{
    (DATA.diagnosis.yellow || []).forEach(it => {{
      const cmdEsc = (it.command || '').replace(/`/g, '').replace(/'/g, "\\'");
      htmlParts.push(`<div class="opt-card yellow">
        <div class="opt-top">
          <div style="display:flex;gap:10px;align-items:flex-start;">
            <input type="checkbox" class="chk" data-score="${{it.score_gain||0}}" data-gb="${{it.size_gb||0}}" onchange="recalc()">
            <div>
              <div class="opt-title">${{it.title}} <span class="badge b-yellow">🟡 黄灯 · 需你确认</span> <span class="badge b-yellow">+${{it.score_gain||0}}分</span></div>
              <div class="opt-path">${{it.path}}</div>
              <div style="font-size:13px;margin-top:6px;">${{it.summary}}</div>
            </div>
          </div>
        </div>
        <div class="pc-grid">
          <div class="pc-box pc-pro"><strong>✅ 优点：</strong>${{it.pros}}</div>
          <div class="pc-box pc-con"><strong>⚠️ 缺点/风险：</strong>${{it.cons}}</div>
          <div class="pc-box pc-rb"><strong>↩️ 回退方案：</strong>${{it.rollback}}</div>
        </div>
        ${{it.command ? `<div class="cmd-box"><code>${{it.command}}</code><button class="copy-btn" onclick="copyCmd(this, '${{cmdEsc}}')">复制命令</button></div>` : ''}}
      </div>`);
    }});
  }}
  if (currentTier === 'all' || currentTier === 'red') {{
    (DATA.diagnosis.red || []).forEach(it => {{
      htmlParts.push(`<div class="opt-card red">
        <div class="opt-title">🔒 ${{it.title}} <span class="badge b-red">🔴 红灯 · 绝对保护</span></div>
        <div style="font-size:13px;margin-top:6px;color:#7f1d1d;">${{it.reason}}</div>
      </div>`);
    }});
  }}
  box.innerHTML = htmlParts.join('') || '<div class="card">当前分类下无待处理项 🎉</div>';
}}

renderBars();
renderOpts();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description="Build Markdown & Interactive HTML PC Health Reports")
    parser.add_argument("--input", required=True, help="Path to scan_data.json")
    parser.add_argument("--md", required=True, help="Output Markdown path")
    parser.add_argument("--html", required=True, help="Output HTML path")
    args = parser.parse_args()

    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    md_path = Path(args.md)
    html_path = Path(args.html)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.parent.mkdir(parents=True, exist_ok=True)

    md_path.write_text(build_markdown(data), encoding="utf-8")
    html_path.write_text(build_html(data), encoding="utf-8")
    print(f"BUILT_REPORTS: md={md_path} ({md_path.stat().st_size}B), html={html_path} ({html_path.stat().st_size}B)")


if __name__ == "__main__":
    main()
