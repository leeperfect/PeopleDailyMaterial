#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""公考教研总控台单页前端界面（桌面 / iPad / 手机自适应，零外部重依赖）。"""

from __future__ import annotations

LOGIN_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>登录 · 公考教研总控台</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    min-height: 100vh; display: flex; align-items: center; justify-content: center;
    background: #faf9f6; color: #18181b;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", sans-serif;
    padding: 20px;
  }
  .card {
    width: 100%; max-width: 380px; background: #fff; border-radius: 16px;
    padding: 32px 28px; border: 1px solid rgba(24,24,27,0.08);
    box-shadow: 0 12px 32px rgba(24,24,27,0.05);
  }
  .tag { font-size: 12px; font-weight: 600; color: #ea580c; letter-spacing: 0.5px; }
  h1 { font-size: 22px; margin-top: 6px; margin-bottom: 8px; }
  p { font-size: 13px; color: #71717a; margin-bottom: 20px; line-height: 1.5; }
  input {
    width: 100%; padding: 11px 14px; font-size: 15px; border-radius: 10px;
    border: 1px solid #d4d4d8; outline: none; margin-bottom: 14px;
    transition: border-color 160ms ease;
  }
  input:focus { border-color: #ea580c; box-shadow: 0 0 0 3px rgba(234,88,12,0.12); }
  button {
    width: 100%; padding: 11px 16px; border: none; border-radius: 10px;
    background: #18181b; color: #fff; font-size: 15px; font-weight: 600;
    cursor: pointer; transition: transform 140ms cubic-bezier(0.23,1,0.32,1), background 160ms ease;
  }
  button:hover { background: #27272a; }
  button:active { transform: scale(0.97); }
  .err { color: #dc2626; font-size: 13px; margin-top: 10px; min-height: 18px; }
</style>
</head>
<body>
  <form class="card" onsubmit="doLogin(event)">
    <div class="tag">人民日报素材库</div>
    <h1>公考教研总控台</h1>
    <p>请输入你设置的访问密码（验证后当前设备 30 天内免输）。</p>
    <input type="password" id="pwd" placeholder="访问密码" autofocus required>
    <button type="submit">进入工作台</button>
    <div class="err" id="err"></div>
  </form>
<script>
async function doLogin(e) {
  e.preventDefault();
  const pwd = document.getElementById('pwd').value;
  const res = await fetch('/api/login', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({password: pwd})
  });
  if (res.ok) { location.href = '/'; }
  else {
    const d = await res.json().catch(() => ({}));
    document.getElementById('err').textContent = d.error || '密码错误';
  }
}
</script>
</body>
</html>
"""


def render_console_html() -> str:
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>公考教研总控台 · 人民日报素材库</title>
<style>
  :root {
    --bg: #faf9f6;
    --surface: #ffffff;
    --surface-subtle: #f4f3ef;
    --ink: #18181b;
    --ink-2: #52525b;
    --ink-3: #86868b;
    --line: rgba(24, 24, 27, 0.08);
    --line-strong: rgba(24, 24, 27, 0.15);
    --brand: #ff6900;
    --brand-dark: #c2410c;
    --brand-soft: #fff3eb;
    --green: #15803d;
    --green-soft: #dcfce7;
    --amber: #b45309;
    --amber-soft: #fef3c7;
    --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
    --ease-drawer: cubic-bezier(0.32, 0.72, 0, 1);
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }

  body {
    background: var(--bg);
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    line-height: 1.55;
    -webkit-font-smoothing: antialiased;
    padding-bottom: 64px;
  }

  /* ====== 顶部导航栏 ====== */
  .topbar {
    position: sticky; top: 0; z-index: 40;
    background: rgba(250, 249, 246, 0.88);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border-bottom: 1px solid var(--line);
  }
  .topbar-inner {
    max-width: 1180px; margin: 0 auto; padding: 12px 20px;
    display: flex; align-items: center; justify-content: space-between; gap: 16px;
    flex-wrap: wrap;
  }
  .brand-wrap { display: flex; align-items: center; gap: 10px; }
  .brand-mark {
    width: 32px; height: 32px; border-radius: 9px;
    background: linear-gradient(135deg, #ff6900, #e65100);
    color: #fff; font-weight: 800; font-size: 16px;
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 2px 8px rgba(255, 105, 0, 0.25);
  }
  .brand-title { font-size: 17px; font-weight: 700; letter-spacing: -0.2px; }
  .brand-sub { font-size: 12px; color: var(--ink-3); }

  .nav-tabs {
    display: flex; gap: 4px; background: var(--surface-subtle);
    padding: 4px; border-radius: 11px; border: 1px solid var(--line);
    overflow-x: auto; max-width: 100%;
  }
  .nav-btn {
    border: none; background: transparent; color: var(--ink-2);
    padding: 7px 14px; border-radius: 8px; font-size: 13.5px; font-weight: 600;
    cursor: pointer; white-space: nowrap; font-family: inherit;
    transition: background 150ms ease, color 150ms ease, transform 120ms var(--ease-out);
  }
  .nav-btn:hover:not(.active) { color: var(--ink); background: rgba(255,255,255,0.55); }
  .nav-btn:active { transform: scale(0.97); }
  .nav-btn.active {
    background: var(--surface); color: var(--ink);
    box-shadow: 0 1px 4px rgba(0,0,0,0.06);
  }
  .nav-badge {
    display: inline-block; margin-left: 5px; padding: 1px 6px;
    font-size: 11px; border-radius: 99px; background: var(--brand-soft); color: var(--brand-dark);
  }

  /* ====== 实时后台任务提示条 ====== */
  .task-banner {
    max-width: 1180px; margin: 12px auto 0; padding: 0 20px;
    display: none;
  }
  .task-banner.show { display: block; }
  .task-banner-inner {
    background: #18181b; color: #fafafa; border-radius: 12px;
    padding: 11px 16px; display: flex; align-items: center; justify-content: space-between; gap: 12px;
    font-size: 13px; box-shadow: 0 6px 20px rgba(24,24,27,0.12);
  }
  .spinner {
    width: 14px; height: 14px; border: 2px solid rgba(255,255,255,0.25);
    border-top-color: #ff6900; border-radius: 50%; display: inline-block;
    animation: spin 0.8s linear infinite; vertical-align: -2px; margin-right: 8px;
  }
  @keyframes spin { to { transform: rotate(360deg); } }

  /* ====== 主内容容器 ====== */
  .main { max-width: 1180px; margin: 20px auto 0; padding: 0 20px; }
  .tab-pane { display: none; }
  .tab-pane.active { display: block; }

  /* ====== 通用按钮与卡片 ====== */
  .btn {
    display: inline-flex; align-items: center; justify-content: center; gap: 6px;
    padding: 8px 15px; border-radius: 9px; font-size: 13.5px; font-weight: 600;
    border: 1px solid var(--line-strong); background: var(--surface); color: var(--ink);
    cursor: pointer; font-family: inherit; white-space: nowrap;
    transition: background 150ms ease, border-color 150ms ease, transform 120ms var(--ease-out);
  }
  .btn:hover:not(:disabled) { background: var(--surface-subtle); }
  .btn:active:not(:disabled) { transform: scale(0.97); }
  .btn:disabled { opacity: 0.45; cursor: not-allowed; }
  .btn-primary {
    background: var(--brand); border-color: var(--brand); color: #fff;
    box-shadow: 0 2px 8px rgba(255, 105, 0, 0.22);
  }
  .btn-primary:hover:not(:disabled) { background: #e65c00; border-color: #e65c00; }
  .btn-sm { padding: 5px 10px; font-size: 12px; border-radius: 7px; }

  .card {
    background: var(--surface); border: 1px solid var(--line);
    border-radius: 14px; padding: 18px 20px;
  }

  .pill {
    display: inline-flex; align-items: center; gap: 5px;
    padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 600;
  }
  .pill-green { background: var(--green-soft); color: var(--green); }
  .pill-amber { background: var(--amber-soft); color: var(--amber); }
  .pill-brand { background: var(--brand-soft); color: var(--brand-dark); }

  /* ====== Tab 1: 今日精选与确认 ====== */
  .day-header {
    display: flex; align-items: center; justify-content: space-between;
    gap: 14px; flex-wrap: wrap; margin-bottom: 16px;
  }
  .date-nav { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .current-date-label { font-size: 20px; font-weight: 700; letter-spacing: -0.3px; min-width: 126px; text-align: center; }
  .day-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }

  .filter-bar {
    display: flex; align-items: center; justify-content: space-between;
    gap: 12px; flex-wrap: wrap; margin-bottom: 14px;
  }
  .tier-pills { display: flex; gap: 6px; flex-wrap: wrap; }
  .tier-tab {
    border: 1px solid var(--line); background: var(--surface); color: var(--ink-2);
    padding: 7px 14px; border-radius: 99px; font-size: 13px; font-weight: 600;
    cursor: pointer; font-family: inherit;
    transition: background 150ms ease, color 150ms ease, border-color 150ms ease, transform 120ms var(--ease-out);
  }
  .tier-tab:active { transform: scale(0.97); }
  .tier-tab.active { background: var(--ink); color: #fff; border-color: var(--ink); }

  .search-input {
    padding: 8px 13px; border-radius: 9px; border: 1px solid var(--line-strong);
    background: var(--surface); font-size: 13.5px; width: 240px; max-width: 100%;
    outline: none; font-family: inherit;
  }
  .search-input:focus { border-color: var(--brand); box-shadow: 0 0 0 3px rgba(255,105,0,0.12); }

  .article-list { display: flex; flex-direction: column; gap: 10px; }
  .art-card {
    background: var(--surface); border: 1px solid var(--line); border-radius: 12px;
    padding: 14px 18px; display: flex; align-items: flex-start; justify-content: space-between; gap: 16px;
    transition: border-color 160ms ease, box-shadow 160ms ease;
  }
  .art-card:hover { border-color: var(--line-strong); box-shadow: 0 4px 14px rgba(0,0,0,0.03); }
  .art-main { flex: 1; min-width: 0; cursor: pointer; }
  .art-meta { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 12px; color: var(--ink-3); margin-bottom: 5px; }
  .tier-tag {
    font-weight: 700; font-size: 11px; padding: 1px 7px; border-radius: 5px;
  }
  .tier-A { background: #fff3eb; color: #c2410c; border: 1px solid rgba(255,105,0,0.25); }
  .tier-B { background: #eff6ff; color: #1d4ed8; border: 1px solid rgba(29,78,216,0.2); }
  .tier-C { background: #f4f4f5; color: #52525b; border: 1px solid rgba(82,82,91,0.2); }
  .override-flag { font-size: 11px; background: #fef9c3; color: #854d0e; padding: 1px 6px; border-radius: 4px; font-weight: 600; }

  .art-title { font-size: 15.5px; font-weight: 650; color: var(--ink); line-height: 1.45; }
  .art-reason { font-size: 12.5px; color: var(--ink-2); margin-top: 5px; }

  .art-controls { display: flex; align-items: center; gap: 4px; flex-shrink: 0; }
  .t-btn {
    border: 1px solid var(--line-strong); background: var(--surface); color: var(--ink-2);
    padding: 5px 9px; border-radius: 7px; font-size: 12px; font-weight: 600; cursor: pointer;
    transition: background 140ms ease, color 140ms ease, transform 120ms var(--ease-out);
  }
  .t-btn:hover { background: var(--surface-subtle); color: var(--ink); }
  .t-btn:active { transform: scale(0.95); }
  .t-btn.on-A { background: #ff6900; border-color: #ff6900; color: #fff; }
  .t-btn.on-B { background: #2563eb; border-color: #2563eb; color: #fff; }
  .t-btn.on-C { background: #52525b; border-color: #52525b; color: #fff; }

  /* ====== Tab 2: 下载与同步月历 ====== */
  .cal-layout { display: grid; grid-template-columns: 1fr 320px; gap: 18px; align-items: start; }
  @media (max-width: 920px) { .cal-layout { grid-template-columns: 1fr; } }

  .cal-legend { display: flex; gap: 16px; flex-wrap: wrap; font-size: 12.5px; color: var(--ink-2); margin-bottom: 14px; }
  .dot-demo { width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-right: 5px; }
  .dot-green { background: #16a34a; }
  .dot-orange { background: #ea580c; }
  .dot-empty { background: #e4e4e7; }

  .months-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 14px; }
  .month-box { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 12px; }
  .month-title { font-size: 13.5px; font-weight: 700; text-align: center; margin-bottom: 8px; color: var(--ink); }
  .wk-row, .days-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 3px; text-align: center; }
  .wk-row span { font-size: 11px; color: var(--ink-3); padding-bottom: 4px; }
  .d-cell {
    aspect-ratio: 1; display: flex; align-items: center; justify-content: center;
    font-size: 12px; border-radius: 7px; position: relative; cursor: pointer;
    color: var(--ink); font-weight: 500;
    transition: background 120ms ease, transform 120ms var(--ease-out);
  }
  .d-cell:hover:not(.empty):not(.future) { background: var(--surface-subtle); transform: scale(1.08); }
  .d-cell.empty, .d-cell.future { color: #d4d4d8; cursor: default; }
  .d-cell.selected-day { outline: 2px solid var(--brand); font-weight: 700; background: var(--brand-soft); }
  .d-cell .s-dot {
    position: absolute; top: 3px; right: 3px; width: 6px; height: 6px; border-radius: 50%;
  }
  .d-cell.synced { background: rgba(22, 163, 74, 0.06); }
  .d-cell.dl-only { background: rgba(234, 88, 12, 0.08); }

  /* ====== Tab 3: 选题看板 ====== */
  .idea-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 12px; }
  .idea-card {
    background: var(--surface); border: 1px solid var(--line); border-radius: 13px;
    padding: 16px; display: flex; flex-direction: column; justify-content: space-between; gap: 12px;
  }
  .idea-card.starred { border-color: rgba(255, 105, 0, 0.45); background: #fffdfb; }
  .idea-title { font-size: 15.5px; font-weight: 700; line-height: 1.45; margin-top: 6px; }
  .idea-angle { font-size: 13px; color: var(--ink-2); margin-top: 6px; line-height: 1.55; }
  .support-chips { display: flex; flex-direction: column; gap: 4px; margin-top: 8px; }
  .sup-link {
    font-size: 12px; color: var(--ink-2); background: var(--surface-subtle);
    padding: 4px 8px; border-radius: 6px; cursor: pointer; text-decoration: none;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .sup-link:hover { color: var(--brand-dark); background: var(--brand-soft); }
  .note-input {
    width: 100%; padding: 7px 10px; border-radius: 7px; border: 1px solid var(--line-strong);
    font-size: 12.5px; font-family: inherit; background: var(--bg);
  }

  /* ====== Tab 4: 状态灯与邮箱设置 ====== */
  .status-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; margin-bottom: 20px; }
  .stat-card h3 { font-size: 13px; color: var(--ink-2); font-weight: 600; }
  .stat-val { font-size: 24px; font-weight: 750; margin: 6px 0 4px; letter-spacing: -0.5px; }
  .stat-desc { font-size: 12.5px; color: var(--ink-3); }

  .settings-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
  @media (max-width: 860px) { .settings-grid { grid-template-columns: 1fr; } }
  .field { margin-bottom: 13px; }
  .field label { display: block; font-size: 13px; font-weight: 600; margin-bottom: 5px; color: var(--ink); }
  .field input, .field select {
    width: 100%; padding: 9px 12px; border-radius: 9px; border: 1px solid var(--line-strong);
    font-size: 14px; font-family: inherit; background: var(--surface);
  }
  .field-hint { font-size: 12px; color: var(--ink-3); margin-top: 4px; line-height: 1.45; }

  /* ====== 右侧原文阅读抽屉 & 邮件预览弹窗 ====== */
  .backdrop {
    position: fixed; inset: 0; background: rgba(24,24,27,0.36); z-index: 80;
    opacity: 0; pointer-events: none; transition: opacity 220ms var(--ease-out);
  }
  .backdrop.open { opacity: 1; pointer-events: auto; }

  .drawer {
    position: fixed; top: 0; right: 0; bottom: 0; width: min(680px, 94vw);
    background: var(--surface); z-index: 90; box-shadow: -12px 0 40px rgba(0,0,0,0.12);
    transform: translateX(102%); transition: transform 280ms var(--ease-drawer);
    display: flex; flex-direction: column;
  }
  .drawer.open { transform: translateX(0); }
  .drawer-head {
    padding: 16px 22px; border-bottom: 1px solid var(--line);
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
  }
  .drawer-body { padding: 24px 26px 48px; overflow-y: auto; flex: 1; }
  .reader-title { font-size: 22px; font-weight: 750; line-height: 1.4; margin-bottom: 10px; }
  .reader-meta { font-size: 13px; color: var(--ink-3); padding-bottom: 16px; border-bottom: 1px solid var(--line); margin-bottom: 18px; }
  .reader-content p { font-size: 16px; line-height: 1.85; color: #27272a; margin-bottom: 14px; text-align: justify; }

  /* ====== 轻提示 Toast ====== */
  .toast {
    position: fixed; bottom: 24px; right: 24px; z-index: 120;
    background: #18181b; color: #fff; padding: 10px 16px; border-radius: 10px;
    font-size: 13.5px; font-weight: 500; box-shadow: 0 8px 24px rgba(0,0,0,0.18);
    transform: translateY(16px); opacity: 0; pointer-events: none;
    transition: transform 200ms var(--ease-out), opacity 200ms var(--ease-out);
  }
  .toast.show { transform: translateY(0); opacity: 1; }

  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation-duration: 0.01ms !important; transition-duration: 0.01ms !important; }
  }
</style>
</head>
<body>

<header class="topbar">
  <div class="topbar-inner">
    <div class="brand-wrap">
      <div class="brand-mark">教</div>
      <div>
        <div class="brand-title">公考教研总控台</div>
        <div class="brand-sub" id="topSub">正在读取资料库状态…</div>
      </div>
    </div>
    <nav class="nav-tabs">
      <button class="nav-btn active" data-tab="daily" onclick="switchTab('daily')">📋 今日精选与确认</button>
      <button class="nav-btn" data-tab="calendar" onclick="switchTab('calendar')">📆 下载与同步月历 <span class="nav-badge" id="pendingBadge" style="display:none">0</span></button>
      <button class="nav-btn" data-tab="ideas" onclick="switchTab('ideas')">💡 选题工作台 <span class="nav-badge" id="starredBadge">0</span></button>
      <button class="nav-btn" data-tab="settings" onclick="switchTab('settings')">🚦 运行状态</button>
    </nav>
  </div>
</header>

<div class="task-banner" id="taskBanner">
  <div class="task-banner-inner">
    <div><span class="spinner" id="taskSpinner"></span><strong id="taskTitle">后台任务运行中</strong>：<span id="taskProgress">…</span></div>
    <button class="btn btn-sm" style="background:#27272a;color:#fff;border-color:#3f3f46" onclick="switchTab('settings')">查看详情</button>
  </div>
</div>

<main class="main">

  <!-- ====== Tab 1: 今日精选与确认 ====== -->
  <section class="tab-pane active" id="pane-daily">
    <div class="card" style="margin-bottom:16px;">
      <div class="day-header">
        <div class="date-nav">
          <button class="btn btn-sm" id="btnPrevDay" onclick="stepDay(-1)">◀ 前一期</button>
          <span class="current-date-label" id="curDateLabel">-</span>
          <button class="btn btn-sm" id="btnNextDay" onclick="stepDay(1)">后一期 ▶</button>
          <button class="btn btn-sm" onclick="jumpLatestDay()">最新期</button>
          <span id="daySyncBadge"></span>
        </div>
        <div class="day-actions">
          <button class="btn btn-primary" id="btnSyncDay" onclick="syncCurrentDay()">✅ 确认并同步今日 A+B 档到 Notion</button>
        </div>
      </div>

      <div class="filter-bar">
        <div class="tier-pills" id="tierPills">
          <button class="tier-tab active" data-tier="A" onclick="setTierFilter('A')">🅰️ A 档必读 (<span id="cntA">0</span>)</button>
          <button class="tier-tab" data-tier="B" onclick="setTierFilter('B')">🅱️ B 档备查 (<span id="cntB">0</span>)</button>
          <button class="tier-tab" data-tier="C" onclick="setTierFilter('C')">🗄️ C 档试运行核对 (<span id="cntC">0</span>)</button>
          <button class="tier-tab" data-tier="ALL" onclick="setTierFilter('ALL')">全部 (<span id="cntAll">0</span>)</button>
        </div>
        <input type="search" class="search-input" id="artSearch" placeholder="按标题、栏目或理由筛选…" oninput="renderArticles()">
      </div>

      <div style="font-size:12.5px;color:var(--ink-3);">
        💡 点击任意文章标题即可在右侧直接阅读全文；若觉得某篇分级不准，直接点右侧 <strong>[A] [B] [C]</strong> 按钮微调（永久记住，不会被自动重跑覆盖）。
      </div>
    </div>

    <div class="article-list" id="articleList"></div>
  </section>

  <!-- ====== Tab 2: 下载与同步月历 ====== -->
  <section class="tab-pane" id="pane-calendar">
    <div class="cal-layout">
      <div class="card">
        <div class="cal-legend">
          <span><i class="dot-demo dot-green"></i><strong>绿点</strong>：已下载且 A+B 档已同步 Notion</span>
          <span><i class="dot-demo dot-orange"></i><strong>橙点</strong>：已下载到本地，待你确认同步 Notion</span>
          <span><i class="dot-demo dot-empty"></i><strong>无点</strong>：尚未下载（点击日期可一键补采）</span>
        </div>
        <div class="months-grid" id="calendarGrid"></div>
      </div>

      <div class="card" id="calDetailCard" style="position:sticky;top:76px;">
        <div style="font-size:12px;color:var(--ink-3);font-weight:600;">选中日期操作面板</div>
        <div style="font-size:22px;font-weight:750;margin:6px 0 10px;" id="calSelDate">请点击左侧日期</div>
        <div id="calSelInfo" style="font-size:13.5px;color:var(--ink-2);margin-bottom:16px;line-height:1.6;">
          点击月历中的任意日期，可查看当日采集篇数、跳去审阅三档清单，或一键后台补采缺漏期次。
        </div>
        <div id="calSelActions" style="display:flex;flex-direction:column;gap:8px;"></div>
      </div>
    </div>
  </section>

  <!-- ====== Tab 3: 选题工作台 ====== -->
  <section class="tab-pane" id="pane-ideas">
    <div class="card" style="margin-bottom:16px;">
      <div class="filter-bar" style="margin-bottom:0;">
        <div class="tier-pills" id="ideaSourcePills">
          <button class="tier-tab active" data-src="starred" onclick="setIdeaSource('starred')">⭐ 我标记的待写 (<span id="cntIdeaStar">0</span>)</button>
          <button class="tier-tab" data-src="people_daily" onclick="setIdeaSource('people_daily')">📰 人民日报选题库 (<span id="cntIdeaPD">0</span>)</button>
          <button class="tier-tab" data-src="hotspot" onclick="setIdeaSource('hotspot')">🔥 APP 评论热点 (<span id="cntIdeaHot">0</span>)</button>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <select id="ideaPrioFilter" class="search-input" style="width:auto;" onchange="renderIdeas()">
            <option value="">全部优先级</option>
            <option value="S">S 级优先</option>
            <option value="A">A 级重点</option>
            <option value="B">B 级常规</option>
          </select>
          <input type="search" class="search-input" id="ideaSearch" placeholder="搜索选题、切口或文章…" oninput="renderIdeas()">
        </div>
      </div>
    </div>
    <div class="idea-grid" id="ideaGrid"></div>
  </section>

  <!-- ====== Tab 4: 运行状态与安全设置 ====== -->
  <section class="tab-pane" id="pane-settings">
    <div class="status-grid" id="healthGrid"></div>

    <div class="settings-grid">
      <div class="card">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px;">
          <h2 style="font-size:17px;">⚡ 快捷补采与任务记录</h2>
          <button class="btn btn-sm" onclick="loadOverview()">🔄 刷新状态</button>
        </div>
        <div id="missingQuickBox" style="margin-bottom:14px;"></div>
        <div id="taskHistoryList" style="display:flex;flex-direction:column;gap:10px;"></div>
      </div>

      <form class="card" onsubmit="saveSettings(event)">
        <h2 style="font-size:17px;margin-bottom:6px;">🔒 公网访问密码保护</h2>
        <p style="font-size:13px;color:var(--ink-3);margin-bottom:16px;line-height:1.55;">
          在本机电脑打开免输密码；部署到腾讯云服务器后，建议设一个访问密码——你在手机或电脑浏览器首次输入一次，即可记住 30 天直接查看当天信息。
        </p>

        <div class="field">
          <label>网页访问密码（留空表示不启用密码）</label>
          <input type="password" id="fAccessPwd" placeholder="设置一个好记的访问密码（已设置时显示 ********）">
        </div>

        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:12px;">
          <button type="submit" class="btn btn-primary">💾 保存访问设置</button>
        </div>
      </form>
    </div>
  </section>

</main>

<!-- ====== 右侧滑出抽屉（阅读文章原文 / 预览早报邮件） ====== -->
<div class="backdrop" id="backdrop" onclick="closeDrawer()"></div>
<aside class="drawer" id="drawer">
  <div class="drawer-head">
    <div style="font-weight:700;font-size:14.5px;" id="drawerHeaderTitle">文章全文</div>
    <div style="display:flex;gap:8px;align-items:center;">
      <a id="drawerOrigLink" href="#" target="_blank" class="btn btn-sm" style="text-decoration:none;display:none;">官网原页 ↗</a>
      <button class="btn btn-sm" onclick="closeDrawer()">✕ 关闭</button>
    </div>
  </div>
  <div class="drawer-body" id="drawerBody"></div>
</aside>

<div class="toast" id="toast"></div>

<script>
let STATE = {
  overview: null,
  currentDate: '',
  dayData: null,
  tierFilter: 'A',
  ideas: null,
  ideaSource: 'starred',
  settings: null,
  selectedCalDate: '',
  pollTimer: null
};

function showToast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove('show'), 2800);
}

function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function switchTab(tab) {
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
  document.querySelectorAll('.tab-pane').forEach(p => p.classList.toggle('active', p.id === 'pane-' + tab));
  if (tab === 'ideas' && !STATE.ideas) loadIdeas();
  if (tab === 'settings' && !STATE.settings) loadSettings();
}

async function api(url, opts) {
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || ('请求失败 ' + res.status));
  return data;
}

async function init() {
  const params = new URLSearchParams(location.search);
  const ov = await api('/api/overview');
  STATE.overview = ov;
  renderOverview();

  const initDate = params.get('date') || ov.latest_date;
  await loadDay(initDate);

  if (params.get('toast') === 'sync_started') {
    showToast('✅ 已接收邮件确认，正在后台同步 Notion…');
    history.replaceState(null, '', '/?date=' + encodeURIComponent(initDate));
  }
  if (params.get('read')) {
    openArticleReader(params.get('read'));
  }
  loadIdeas();
  loadSettings();
}

async function loadOverview() {
  STATE.overview = await api('/api/overview');
  renderOverview();
}

function renderOverview() {
  const ov = STATE.overview;
  if (!ov) return;
  const pendingCnt = ov.unsynced_dates.length;
  document.getElementById('topSub').textContent =
    `共收录 ${ov.total_articles.toLocaleString()} 篇 · 最新期次 ${ov.latest_date} · 已标绿 ${ov.synced_dates.length} 天`;

  const pBadge = document.getElementById('pendingBadge');
  if (pendingCnt > 0) {
    pBadge.style.display = 'inline-block';
    pBadge.textContent = pendingCnt + ' 待同步';
  } else {
    pBadge.style.display = 'none';
  }

  renderCalendar();
  renderHealthAndTasks();
  manageTaskPolling();
}

async function loadDay(dt) {
  STATE.currentDate = dt;
  const data = await api('/api/day?date=' + encodeURIComponent(dt));
  STATE.dayData = data;
  document.getElementById('curDateLabel').textContent = data.date;
  document.getElementById('btnPrevDay').disabled = !data.prev_date;
  document.getElementById('btnNextDay').disabled = !data.next_date;

  document.getElementById('cntA').textContent = data.counts.A || 0;
  document.getElementById('cntB').textContent = data.counts.B || 0;
  document.getElementById('cntC').textContent = data.counts.C || 0;
  document.getElementById('cntAll').textContent = data.counts.total || 0;

  const badge = document.getElementById('daySyncBadge');
  const syncBtn = document.getElementById('btnSyncDay');
  if (data.counts.total === 0) {
    badge.innerHTML = '<span class="pill pill-amber">⚪ 该日尚未采集入库</span>';
    syncBtn.textContent = '📥 一键采集该日期整期报纸';
    syncBtn.onclick = () => collectIssueForDate(data.date);
  } else if (data.is_synced) {
    badge.innerHTML = '<span class="pill pill-green">🟢 已同步 Notion</span>';
    syncBtn.textContent = '🔄 重新核对同步 A+B 档到 Notion';
    syncBtn.onclick = () => syncCurrentDay();
  } else {
    badge.innerHTML = '<span class="pill pill-amber">🟠 待确认同步 Notion</span>';
    syncBtn.textContent = `✅ 确认并同步今日 A+B 档 (${(data.counts.A||0)+(data.counts.B||0)}篇) 到 Notion`;
    syncBtn.onclick = () => syncCurrentDay();
  }

  renderArticles();
}

function stepDay(dir) {
  if (!STATE.dayData) return;
  const target = dir < 0 ? STATE.dayData.prev_date : STATE.dayData.next_date;
  if (target) loadDay(target);
}

function jumpLatestDay() {
  if (STATE.overview && STATE.overview.latest_date) loadDay(STATE.overview.latest_date);
}

function setTierFilter(t) {
  STATE.tierFilter = t;
  document.querySelectorAll('#tierPills .tier-tab').forEach(b => b.classList.toggle('active', b.dataset.tier === t));
  renderArticles();
}

function renderArticles() {
  const box = document.getElementById('articleList');
  const data = STATE.dayData;
  if (!data || data.counts.total === 0) {
    box.innerHTML = `<div class="card" style="text-align:center;padding:36px 20px;color:var(--ink-2);">
      <div style="font-size:16px;font-weight:700;margin-bottom:8px;">${esc(STATE.currentDate)} 尚未采集《人民日报》正式版</div>
      <div style="font-size:13px;color:var(--ink-3);margin-bottom:16px;">点击下方按钮即可在后台自动抓取整期报纸并完成 A/B/C 分级。</div>
      <button class="btn btn-primary" onclick="collectIssueForDate('${esc(STATE.currentDate)}')">📥 立即后台采集 ${esc(STATE.currentDate)}</button>
    </div>`;
    return;
  }

  const q = document.getElementById('artSearch').value.trim().toLowerCase();
  const filtered = data.articles.filter(a => {
    if (STATE.tierFilter !== 'ALL' && a.effective_tier !== STATE.tierFilter) return false;
    if (q) {
      const hay = `${a.title} ${a.section_name} ${a.reason} ${a.author}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  if (!filtered.length) {
    box.innerHTML = `<div class="card" style="text-align:center;color:var(--ink-3);padding:28px;">当前筛选条件下暂无文章</div>`;
    return;
  }

  box.innerHTML = filtered.map(a => {
    const t = a.effective_tier;
    const sec = `第${String(a.section_no || '').padStart(2, '0')}版 · ${a.section_name || '要闻'}`;
    const ovTag = a.manual_override
      ? `<span class="override-flag">人工定为 ${esc(a.manual_override)} 档</span>`
      : '';
    const resetBtn = a.manual_override
      ? `<button class="t-btn" title="恢复自动分级" onclick="changeTier('${esc(a.article_id)}','CLEAR')">恢复</button>`
      : '';
    return `
      <div class="art-card">
        <div class="art-main" onclick="openArticleReader('${esc(a.article_id)}')">
          <div class="art-meta">
            <span class="tier-tag tier-${t}">${t} 档</span>
            <span>${esc(sec)}</span>
            <span>· ${a.word_count || 0} 字</span>
            ${a.author ? `<span>· ${esc(a.author)}</span>` : ''}
            ${ovTag}
          </div>
          <div class="art-title">${esc(a.title)}</div>
          <div class="art-reason">入选依据：${esc(a.reason || '常规分级')}</div>
        </div>
        <div class="art-controls">
          <button class="t-btn ${t==='A'?'on-A':''}" onclick="changeTier('${esc(a.article_id)}','A')">A 必读</button>
          <button class="t-btn ${t==='B'?'on-B':''}" onclick="changeTier('${esc(a.article_id)}','B')">B 备查</button>
          <button class="t-btn ${t==='C'?'on-C':''}" onclick="changeTier('${esc(a.article_id)}','C')">C 存档</button>
          ${resetBtn}
        </div>
      </div>`;
  }).join('');
}

async function changeTier(articleId, tier) {
  try {
    const res = await api('/api/article/tier', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({article_id: articleId, tier: tier})
    });
    if (res.day) {
      STATE.dayData = res.day;
      document.getElementById('cntA').textContent = res.day.counts.A || 0;
      document.getElementById('cntB').textContent = res.day.counts.B || 0;
      document.getElementById('cntC').textContent = res.day.counts.C || 0;
      document.getElementById('cntAll').textContent = res.day.counts.total || 0;
      renderArticles();
    }
    showToast(tier === 'CLEAR' ? '已恢复为自动分级' : `已调整为 ${tier} 档（永久生效）`);
    if (res.notion_reset) {
      setTimeout(() => showToast('🟠 该日 Notion 内容已变化，已改回待同步，请点「确认并同步」补同步'), 1600);
      loadDay(STATE.currentDate);
    }
    loadOverview();
  } catch (e) {
    showToast('❌ ' + e.message);
  }
}

async function openArticleReader(articleId) {
  const drawer = document.getElementById('drawer');
  const backdrop = document.getElementById('backdrop');
  const body = document.getElementById('drawerBody');
  document.getElementById('drawerHeaderTitle').textContent = '文章原文阅读';
  body.innerHTML = '<div style="color:var(--ink-3);padding:20px 0;">正在加载全文…</div>';
  drawer.classList.add('open');
  backdrop.classList.add('open');

  try {
    const a = await api('/api/article?id=' + encodeURIComponent(articleId));
    const link = document.getElementById('drawerOrigLink');
    if (a.source_url) { link.href = a.source_url; link.style.display = 'inline-flex'; }
    else { link.style.display = 'none'; }

    const paras = String(a.content || '').split(/\\n+/).filter(Boolean)
      .map(p => `<p>${esc(p)}</p>`).join('');
    body.innerHTML = `
      <div style="margin-bottom:10px;">
        <span class="tier-tag tier-${a.effective_tier}">${a.effective_tier} 档</span>
        <span style="font-size:12.5px;color:var(--ink-2);margin-left:8px;">${esc(a.reason)}</span>
      </div>
      <h1 class="reader-title">${esc(a.title)}</h1>
      <div class="reader-meta">
        ${esc(a.date)} ｜ 第${String(a.section_no||'').padStart(2,'0')}版·${esc(a.section_name||'')}
        ${a.author ? ` ｜ 作者：${esc(a.author)}` : ''} ｜ ${a.word_count || 0} 字
      </div>
      <div style="margin-bottom:18px;display:flex;gap:6px;align-items:center;">
        <span style="font-size:12.5px;color:var(--ink-3);">快速调档：</span>
        <button class="t-btn ${a.effective_tier==='A'?'on-A':''}" onclick="changeTier('${esc(a.article_id)}','A')">设为 A 必读</button>
        <button class="t-btn ${a.effective_tier==='B'?'on-B':''}" onclick="changeTier('${esc(a.article_id)}','B')">设为 B 备查</button>
        <button class="t-btn ${a.effective_tier==='C'?'on-C':''}" onclick="changeTier('${esc(a.article_id)}','C')">设为 C 存档</button>
      </div>
      <div class="reader-content">${paras || '<p>暂无正文内容</p>'}</div>
    `;
  } catch (e) {
    body.innerHTML = `<div style="color:#dc2626;">加载失败：${esc(e.message)}</div>`;
  }
}

function closeDrawer() {
  document.getElementById('drawer').classList.remove('open');
  document.getElementById('backdrop').classList.remove('open');
}

async function syncCurrentDay(dateOverride) {
  const dt = dateOverride || STATE.currentDate;
  if (!dt) return;
  try {
    await api('/api/tasks/sync-notion', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({date: dt})
    });
    showToast(`☁️ 已启动后台同步 ${dt} (A+B 档) 到 Notion`);
    await loadOverview();
  } catch (e) {
    showToast('❌ ' + e.message);
  }
}

async function collectIssueForDate(dt) {
  if (!dt) return;
  try {
    await api('/api/tasks/collect-issue', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({date: dt})
    });
    showToast(`📥 已启动后台采集 ${dt} 《人民日报》整期`);
    await loadOverview();
  } catch (e) {
    showToast('❌ ' + e.message);
  }
}

/* ====== 月历渲染 ====== */
function renderCalendar() {
  const ov = STATE.overview;
  if (!ov) return;
  const syncedSet = new Set(ov.synced_dates);
  const dlSet = new Set(ov.downloaded_dates);
  const today = ov.today;
  const curYear = parseInt(today.slice(0, 4), 10);
  const curMonth = parseInt(today.slice(5, 7), 10);

  const months = [];
  for (let y of [curYear, curYear - 1]) {
    const maxM = (y === curYear) ? curMonth : 12;
    for (let m = maxM; m >= 1; m--) months.push([y, m]);
  }

  const grid = document.getElementById('calendarGrid');
  grid.innerHTML = months.map(([y, m]) => {
    const firstDay = new Date(y, m - 1, 1);
    const startOffset = (firstDay.getDay() + 6) % 7; // 周一=0
    const daysInMonth = new Date(y, m, 0).getDate();
    let cells = '';
    for (let i = 0; i < startOffset; i++) cells += '<div class="d-cell empty"></div>';
    for (let d = 1; d <= daysInMonth; d++) {
      const ds = `${y}-${String(m).padStart(2,'0')}-${String(d).padStart(2,'0')}`;
      const isFuture = ds > today;
      const isSynced = syncedSet.has(ds);
      const isDl = dlSet.has(ds);
      let cls = 'd-cell';
      let dot = '';
      if (isFuture) cls += ' future';
      else if (isSynced) { cls += ' synced'; dot = '<span class="s-dot dot-green"></span>'; }
      else if (isDl) { cls += ' dl-only'; dot = '<span class="s-dot dot-orange"></span>'; }
      if (STATE.selectedCalDate === ds) cls += ' selected-day';
      const clickAttr = isFuture ? '' : `onclick="selectCalendarDate('${ds}')"`;
      cells += `<div class="${cls}" ${clickAttr}>${dot}${d}</div>`;
    }
    return `<div class="month-box">
      <div class="month-title">${y} 年 ${m} 月</div>
      <div class="wk-row"><span>一</span><span>二</span><span>三</span><span>四</span><span>五</span><span>六</span><span>日</span></div>
      <div class="days-grid">${cells}</div>
    </div>`;
  }).join('');
}

function selectCalendarDate(ds) {
  STATE.selectedCalDate = ds;
  renderCalendar();
  const ov = STATE.overview;
  const counts = (ov.date_counts || {})[ds];
  const isSynced = ov.synced_dates.includes(ds);
  const isDl = ov.downloaded_dates.includes(ds);

  document.getElementById('calSelDate').textContent = ds;
  const info = document.getElementById('calSelInfo');
  const acts = document.getElementById('calSelActions');

  if (counts) {
    info.innerHTML = `
      <div>状态：${isSynced ? '<strong style="color:var(--green)">🟢 已下载并同步 Notion</strong>' : '<strong style="color:var(--amber)">🟠 已下载本地，待确认同步 Notion</strong>'}</div>
      <div style="margin-top:6px;">全期共 <strong>${counts.total}</strong> 篇：A 档必读 <strong>${counts.A}</strong> 篇 ｜ B 档备查 <strong>${counts.B}</strong> 篇 ｜ C 档存档 <strong>${counts.C}</strong> 篇</div>
    `;
    acts.innerHTML = `
      <button class="btn btn-primary" onclick="loadDay('${ds}');switchTab('daily')">📋 查看/微调该日精选清单</button>
      ${!isSynced ? `<button class="btn" onclick="syncCurrentDay('${ds}')">☁️ 同步该日 A+B 档到 Notion</button>` : ''}
    `;
  } else if (isDl) {
    info.textContent = '本地已有早期存档文件。';
    acts.innerHTML = `<button class="btn" onclick="syncCurrentDay('${ds}')">☁️ 同步到 Notion</button>`;
  } else {
    info.innerHTML = `<span style="color:var(--amber);font-weight:600;">⚪ 该日期尚未采集入库</span><div style="margin-top:6px;">无需打开终端，点击下方按钮即可自动从人民日报官网抓取整期并完成三档分级。</div>`;
    acts.innerHTML = `<button class="btn btn-primary" onclick="collectIssueForDate('${ds}')">📥 一键补采 ${ds} 整期报纸</button>`;
  }
}

/* ====== Tab 3: 选题工作台 ====== */
async function loadIdeas() {
  STATE.ideas = await api('/api/ideas');
  updateIdeaCounters();
  renderIdeas();
}

function updateIdeaCounters() {
  if (!STATE.ideas) return;
  const pd = STATE.ideas.people_daily_ideas || [];
  const hot = STATE.ideas.hotspot_topics || [];
  const starCnt = pd.filter(x => x.selected).length + hot.filter(x => x.selected).length;
  document.getElementById('cntIdeaStar').textContent = starCnt;
  document.getElementById('cntIdeaPD').textContent = pd.length;
  document.getElementById('cntIdeaHot').textContent = hot.length;
  document.getElementById('starredBadge').textContent = starCnt;
}

function setIdeaSource(src) {
  STATE.ideaSource = src;
  document.querySelectorAll('#ideaSourcePills .tier-tab').forEach(b => b.classList.toggle('active', b.dataset.src === src));
  renderIdeas();
}

function renderIdeas() {
  const grid = document.getElementById('ideaGrid');
  if (!STATE.ideas) { grid.innerHTML = ''; return; }
  let list = [];
  if (STATE.ideaSource === 'people_daily') list = STATE.ideas.people_daily_ideas;
  else if (STATE.ideaSource === 'hotspot') list = STATE.ideas.hotspot_topics;
  else list = [
    ...STATE.ideas.people_daily_ideas.filter(x => x.selected),
    ...STATE.ideas.hotspot_topics.filter(x => x.selected)
  ];

  const prio = document.getElementById('ideaPrioFilter').value;
  const q = document.getElementById('ideaSearch').value.trim().toLowerCase();
  list = list.filter(x => {
    if (prio && x.priority !== prio) return false;
    if (q && !(`${x.title} ${x.angle} ${x.note}`).toLowerCase().includes(q)) return false;
    return true;
  });

  if (!list.length) {
    grid.innerHTML = `<div class="card" style="grid-column:1/-1;text-align:center;padding:32px;color:var(--ink-3);">
      ${STATE.ideaSource === 'starred' ? '还没有标记「待写」的选题，可切到「人民日报选题库」或「APP 评论热点」点 ⭐ 加入待写清单。' : '未找到匹配的选题'}
    </div>`;
    return;
  }

  grid.innerHTML = list.slice(0, 80).map(item => {
    const sups = (item.supports || []).slice(0, 4).map(s => {
      if (s.article_id && s.article_id.startsWith('people_daily_')) {
        return `<div class="sup-link" onclick="openArticleReader('${esc(s.article_id)}')">📄 ${esc(s.date)} ${esc(s.title)}</div>`;
      }
      return `<a class="sup-link" href="${esc(s.url || '#')}" target="_blank">🔗 ${esc(s.date)} ${esc(s.title)}</a>`;
    }).join('');

    return `<div class="idea-card ${item.selected ? 'starred' : ''}">
      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div>
            <span class="pill pill-brand">${esc(item.priority)} 级 · ${esc(item.source_label)}</span>
            <span style="font-size:12px;color:var(--ink-3);margin-left:6px;">${esc(item.date)}</span>
          </div>
          <button class="btn btn-sm ${item.selected ? 'btn-primary' : ''}" onclick="toggleIdeaStar('${esc(item.source)}','${esc(item.id)}',${!item.selected})">
            ${item.selected ? '⭐ 已标待写' : '☆ 标记待写'}
          </button>
        </div>
        <div class="idea-title">${esc(item.title)}</div>
        ${item.angle ? `<div class="idea-angle">${esc(item.angle)}</div>` : ''}
        ${sups ? `<div class="support-chips">${sups}</div>` : ''}
      </div>
      <div style="display:flex;gap:6px;align-items:center;padding-top:8px;border-top:1px solid var(--line);">
        <input class="note-input" placeholder="随手记一句切口或想法，回车保存…" value="${esc(item.note || '')}"
          onchange="saveIdeaNote('${esc(item.source)}','${esc(item.id)}',this.value)">
      </div>
    </div>`;
  }).join('');
}

async function toggleIdeaStar(source, id, nextVal) {
  await api('/api/ideas/update', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({source, id, selected: nextVal})
  });
  const pool = source === 'people_daily' ? STATE.ideas.people_daily_ideas : STATE.ideas.hotspot_topics;
  const target = pool.find(x => x.id === id);
  if (target) target.selected = nextVal;
  updateIdeaCounters();
  renderIdeas();
  showToast(nextVal ? '⭐ 已加入你的待写清单' : '已移出待写清单');
}

async function saveIdeaNote(source, id, note) {
  await api('/api/ideas/update', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({source, id, note})
  });
  showToast('💾 选题备注已保存');
}

/* ====== Tab 4: 状态看板与邮箱设置 ====== */
function renderHealthAndTasks() {
  const ov = STATE.overview;
  if (!ov) return;
  const h = ov.health;
  document.getElementById('healthGrid').innerHTML = `
    <div class="card stat-card">
      <h3>📰 人民日报正式版库</h3>
      <div class="stat-val">${h.people_daily.total.toLocaleString()} <span style="font-size:13px;font-weight:500;">篇</span></div>
      <div class="stat-desc">最新期次：<strong>${esc(h.people_daily.latest_date)}</strong> ${h.people_daily.today_ready ? '🟢 今日已就绪' : '🟠 今日待采集'}</div>
    </div>
    <div class="card stat-card">
      <h3>☁️ Notion 同步状态</h3>
      <div class="stat-val">${h.notion.synced_count} <span style="font-size:13px;font-weight:500;">天已标绿</span></div>
      <div class="stat-desc">${h.notion.pending_count === 0 ? '🟢 全部已下载日期均已同步' : `🟠 尚有 ${h.notion.pending_count} 天待确认同步`}</div>
    </div>
    <div class="card stat-card">
      <h3>🔥 APP 评论与热点库</h3>
      <div class="stat-val">${h.peopleapp.total.toLocaleString()} <span style="font-size:13px;font-weight:500;">条</span></div>
      <div class="stat-desc">最新更新：${esc(h.peopleapp.latest_date)}</div>
    </div>
    <div class="card stat-card">
      <h3>🏛️ 国务院政策资料库</h3>
      <div class="stat-val">${h.gov_policy.total.toLocaleString()} <span style="font-size:13px;font-weight:500;">篇</span></div>
      <div class="stat-desc">最新政策日：${esc(h.gov_policy.latest_date)}</div>
    </div>
  `;

  const miss = h.people_daily.missing_recent || [];
  const mBox = document.getElementById('missingQuickBox');
  if (miss.length) {
    mBox.innerHTML = `<div style="padding:12px;background:var(--amber-soft);border-radius:10px;font-size:13px;color:var(--amber);">
      <strong>发现近 30 天未入库期次：</strong> ${miss.map(d =>
        `<button class="btn btn-sm" style="margin:3px 4px 3px 0;" onclick="collectIssueForDate('${d}')">📥 补采 ${d}</button>`
      ).join('')}
    </div>`;
  } else {
    mBox.innerHTML = `<div style="padding:10px 12px;background:var(--green-soft);border-radius:10px;font-size:13px;color:var(--green);">
      🟢 近 30 天《人民日报》正式版全部齐全，无缺漏日期。
    </div>`;
  }

  const tasks = ov.tasks || [];
  const tList = document.getElementById('taskHistoryList');
  if (!tasks.length) {
    tList.innerHTML = `<div style="font-size:13px;color:var(--ink-3);padding:12px 0;">本次启动后暂无手动任务记录。</div>`;
  } else {
    tList.innerHTML = tasks.slice(0, 8).map(t => `
      <div style="padding:10px 12px;border:1px solid var(--line);border-radius:9px;font-size:12.5px;">
        <div style="display:flex;justify-content:space-between;font-weight:600;">
          <span>${esc(t.title)}</span>
          <span>${t.status === 'running' ? '⏳ 运行中' : (t.status === 'succeeded' ? '✅ 成功' : '❌ 失败')}</span>
        </div>
        <div style="color:var(--ink-2);margin-top:4px;">${esc(t.progress_line)}</div>
        <div style="color:var(--ink-3);font-size:11.5px;margin-top:3px;">开始于 ${esc(t.started_at)} ${t.finished_at ? '· 完成于 ' + esc(t.finished_at) : ''}</div>
      </div>
    `).join('');
  }
}

function manageTaskPolling() {
  const tasks = (STATE.overview && STATE.overview.tasks) || [];
  const running = tasks.find(t => t.status === 'running');
  const banner = document.getElementById('taskBanner');
  if (running) {
    banner.classList.add('show');
    document.getElementById('taskTitle').textContent = running.title;
    document.getElementById('taskProgress').textContent = running.progress_line;
    if (!STATE.pollTimer) {
      STATE.pollTimer = setInterval(async () => {
        await loadOverview();
        const stillRunning = (STATE.overview.tasks || []).find(t => t.status === 'running');
        if (!stillRunning) {
          clearInterval(STATE.pollTimer);
          STATE.pollTimer = null;
          await loadDay(STATE.currentDate);
          showToast('🎉 后台任务已完成，页面数据已自动刷新！');
        }
      }, 2000);
    }
  } else {
    banner.classList.remove('show');
  }
}

async function loadSettings() {
  const s = await api('/api/settings');
  STATE.settings = s;
  document.getElementById('fAccessPwd').value = s.access_password || '';
}

async function saveSettings(e) {
  if (e) e.preventDefault();
  const payload = {
    access_password: document.getElementById('fAccessPwd').value,
  };
  const res = await api('/api/settings', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload)
  });
  STATE.settings = res.settings;
  showToast('✅ 访问设置已保存');
}

init();
</script>
</body>
</html>
"""
