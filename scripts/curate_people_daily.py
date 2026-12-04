#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
人民日报三档分级、历史回测与每日精选清单生成工具。

功能：
1. `--backtest`：基于 2025-01～2026-10 手动挑选样本（18,744 篇）、教研/成稿实际引用样本
   与 2026-10-23 以来全量采集期次运行回测校验，输出 Markdown 报告与 JSON 指标。
2. `--tier-all`：为 `data/core/articles.sqlite` 全库文章生成并写入 `article_tiers`（保留人工微调）。
3. `--date YYYY-MM-DD` / `--start ... --end ...`：对指定日期分级并生成《今日精选清单》
   （A 档必读详列、B 档备查列题、试运行期附 C 档标题核对区），同时刷新总览索引。
4. `--set-tier ARTICLE_ID A|B|C [--note ...]`：老师对单篇误判一键微调，自动重出当日清单。
"""

from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from modules.article_database import DEFAULT_DB_PATH, ArticleStore
from modules.article_identity import normalize_date
from modules.article_tiering import (
    RULE_VERSION,
    VALID_TIERS,
    apply_tier_override,
    evaluate_articles_batch,
    init_tier_schema,
    upsert_article_tiers,
)

CURATION_DIR = PROJECT_ROOT / "data" / "analysis" / "daily_curation"
BACKTEST_MD_PATH = CURATION_DIR / "backtest-report.md"
BACKTEST_JSON_PATH = PROJECT_ROOT / "data" / "exports" / "article_tiering_backtest.json"

MANUAL_START = "2025-01-01"
MANUAL_END = "2026-10-22"
FULL_ISSUE_START = "2026-10-23"
TRIAL_START = "2026-12-01"
TRIAL_END = "2026-12-15"


def collect_cited_article_ids(root: Path, core_conn: sqlite3.Connection) -> Set[str]:
    """汇总选题库、素材卡、公众号成稿与热点课程中实际引用过的正式版 article_id。"""
    cited: Set[str] = set()
    mat_db = root / "data" / "core" / "material_assets.sqlite"
    if mat_db.exists():
        uri = mat_db.resolve().as_uri() + "?mode=ro"
        with sqlite3.connect(uri, uri=True) as mconn:
            for (raw_json,) in mconn.execute("SELECT support_article_ids_json FROM content_ideas"):
                try:
                    cited.update(json.loads(raw_json or "[]"))
                except Exception:
                    pass
            for (aid,) in mconn.execute("SELECT article_id FROM material_cards WHERE article_id IS NOT NULL"):
                cited.add(aid)

    for p in (root / "data" / "hotspot_teaching" / "editorial").glob("*.json"):
        txt = p.read_text(encoding="utf-8", errors="ignore")
        cited.update(re.findall(r"people_daily_\d{8}_[a-zA-Z0-9_-]+", txt))

    url_to_id = {
        r[1]: r[0]
        for r in core_conn.execute("SELECT article_id, source_url FROM articles WHERE source_url != ''")
    }
    for p in (root / "data" / "articles").rglob("*.md"):
        txt = p.read_text(encoding="utf-8", errors="ignore")
        cited.update(re.findall(r"people_daily_\d{8}_[a-zA-Z0-9_-]+", txt))
        for u in re.findall(r"https?://paper\.people\.com\.cn/[^\s\)\]>\"'`]+", txt):
            if u in url_to_id:
                cited.add(url_to_id[u])

    db_ids = {r[0] for r in core_conn.execute("SELECT article_id FROM articles")}
    return cited & db_ids


def run_backtest(db_path: Path, *, write_reports: bool = True) -> Dict:
    """运行全库回测并核验 ≥90%（历史手选）与 ≥95%（实际引用）双门槛。"""
    uri = db_path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        cited_ids = collect_cited_article_ids(PROJECT_ROOT, conn)
        rows = [dict(r) for r in conn.execute("SELECT * FROM articles ORDER BY date, section_no, article_id")]
    finally:
        conn.close()

    evaluated = evaluate_articles_batch(rows)

    def summarize(items: List[Tuple[Dict, Dict]]) -> Dict:
        total = len(items)
        days = len({a["date"] for a, _ in items}) or 1
        cnt = collections.Counter(res["tier"] for _, res in items)
        ab = cnt["A"] + cnt["B"]
        return {
            "total_articles": total,
            "days": days,
            "tier_A": cnt["A"],
            "tier_B": cnt["B"],
            "tier_C": cnt["C"],
            "share_A": round(cnt["A"] / total, 4) if total else 0.0,
            "share_B": round(cnt["B"] / total, 4) if total else 0.0,
            "share_C": round(cnt["C"] / total, 4) if total else 0.0,
            "ab_count": ab,
            "ab_recall_or_share": round(ab / total, 4) if total else 0.0,
            "avg_A_per_day": round(cnt["A"] / days, 2),
            "avg_B_per_day": round(cnt["B"] / days, 2),
            "avg_C_per_day": round(cnt["C"] / days, 2),
            "avg_AB_per_day": round(ab / days, 2),
        }

    manual_items = [(a, r) for a, r in evaluated if MANUAL_START <= a["date"] <= MANUAL_END]
    cited_items = [(a, r) for a, r in evaluated if a["article_id"] in cited_ids]
    full_items = [(a, r) for a, r in evaluated if a["date"] >= FULL_ISSUE_START]

    weekday_full_items = [
        (a, r)
        for a, r in full_items
        if datetime.strptime(a["date"], "%Y-%m-%d").weekday() < 5
    ]

    manual_stats = summarize(manual_items)
    cited_stats = summarize(cited_items)
    full_stats = summarize(full_items)
    weekday_stats = summarize(weekday_full_items)

    cited_in_c = [
        {
            "article_id": a["article_id"],
            "date": a["date"],
            "section_no": a.get("section_no") or "",
            "section_name": (a.get("section_name") or "").strip(),
            "word_count": a.get("word_count") or 0,
            "title": a.get("title") or "",
            "score": r["score"],
            "reason": r["reason"],
            "is_duplicate_continuation": r["is_duplicate_continuation"],
        }
        for a, r in cited_items
        if r["tier"] == "C"
    ]

    report = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "rule_version": RULE_VERSION,
        "thresholds": {
            "manual_ab_target": 0.90,
            "cited_ab_target": 0.95,
            "manual_passed": manual_stats["ab_recall_or_share"] >= 0.90,
            "cited_passed": cited_stats["ab_recall_or_share"] >= 0.95,
        },
        "manual_selection_2025_2026": manual_stats,
        "actually_cited_articles": cited_stats,
        "full_issues_since_20261023": full_stats,
        "full_weekdays_since_20261023": weekday_stats,
        "cited_classified_as_C": cited_in_c,
    }

    if write_reports:
        BACKTEST_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
        BACKTEST_JSON_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _write_backtest_markdown(report)

    return report


def _write_backtest_markdown(report: Dict) -> None:
    CURATION_DIR.mkdir(parents=True, exist_ok=True)
    m = report["manual_selection_2025_2026"]
    c = report["actually_cited_articles"]
    f = report["full_issues_since_20261023"]
    fw = report["full_weekdays_since_20261023"]
    th = report["thresholds"]

    lines = [
        "# 人民日报三档自动分级 · 历史回测验证报告",
        "",
        f"- 生成时间：`{report['generated_at']}`",
        f"- 规则版本：`{report['rule_version']}`",
        f"- 验证结论：**{'全部达标（通过上线门槛）' if th['manual_passed'] and th['cited_passed'] else '未达标，需继续调优'}**",
        "",
        "## 一、核心指标对照",
        "",
        "| 评估样本集 | 天数 | 文章总数 | A 档（必读） | B 档（备查） | C 档（存档） | A+B 覆盖率 / 占比 | 目标门槛 | 结果 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
        f"| 2025—2026 手动挑选库 | {m['days']} | {m['total_articles']} | {m['tier_A']} ({m['share_A']:.1%}) | {m['tier_B']} ({m['share_B']:.1%}) | {m['tier_C']} ({m['share_C']:.1%}) | **{m['ab_recall_or_share']:.2%}** | ≥ 90.00% | {'✅ 达标' if th['manual_passed'] else '❌ 未达标'} |",
        f"| 选题/成稿/授课实际引用 | {c['days']} | {c['total_articles']} | {c['tier_A']} ({c['share_A']:.1%}) | {c['tier_B']} ({c['share_B']:.1%}) | {c['tier_C']} ({c['share_C']:.1%}) | **{c['ab_recall_or_share']:.2%}** | ≥ 95.00% | {'✅ 达标' if th['cited_passed'] else '❌ 未达标'} |",
        f"| 近期全量期次（含周末） | {f['days']} | {f['total_articles']} | {f['tier_A']} ({f['avg_A_per_day']}/天) | {f['tier_B']} ({f['avg_B_per_day']}/天) | {f['tier_C']} ({f['avg_C_per_day']}/天) | {f['ab_recall_or_share']:.1%} ({f['avg_AB_per_day']}/天) | 过滤外事/副刊/简讯 | ✅ 减负约 {f['share_C']:.0%} |",
        f"| 近期全量工作日（20版） | {fw['days']} | {fw['total_articles']} | {fw['tier_A']} ({fw['avg_A_per_day']}/天) | {fw['tier_B']} ({fw['avg_B_per_day']}/天) | {fw['tier_C']} ({fw['avg_C_per_day']}/天) | {fw['ab_recall_or_share']:.1%} ({fw['avg_AB_per_day']}/天) | A 档日常精读层 | ✅ 日均 {fw['avg_A_per_day']} 篇 |",
        "",
        "## 二、分级规则要点（可解释打分）",
        "",
        "1. **直接归入 C 档（仅本地全库留存，不同步 Notion）**：",
        "   - 同日跨版转版重复篇章（保留前版主篇进入 A/B 档，后版重复篇标 C 防重）；",
        "   - `图片报道`、`八方速递`、`广告`、`公告` 等版面非正文或专版；",
        "   - 无记者署名且无栏目括注的银行/电网/企业/高校宣传专稿；",
        "   - 外事礼仪、双边会见/会谈/贺电/出访简讯，以及人事任免与执纪简讯。",
        "2. **优先晋升 A 档（每日教研与选题默认只读层）**：",
        "   - `评论`、`理论` 版重点文章及头版重磅长文；",
        "   - 核心栏目：`人民时评`、`人民论坛`、`评论员观察`、`现场评论`、`今日谈`、`思想纵横`、`专题深思`、`有的放矢`、`民生一线`、`政策解读`、`权威访谈`、`金台视线`、`活力中国调研行`、`习近平经济思想实践调查报告`、`经济新方位` 等；",
        "   - `政治`、`社会`、`经济`、`法治`、`生态`、`民生`、`党建` 等核心版面中命中公考申论/面试高频母题的深度报道。",
        "3. **归入 B 档（按主题需要调取，随 A 档同步 Notion）**：",
        "   - 国内要闻常规政策动态、`财经`、`科技`、`文化`、`读者来信`（含 `身边事`、`建议`、`反馈`）、群众体育、文化两创等具有案例备查价值的报道。",
        "",
        f"## 三、实际引用文章落入 C 档的个案核查（共 {len(report['cited_classified_as_C'])} 篇 / {c['total_articles']} 篇）",
        "",
    ]

    if report["cited_classified_as_C"]:
        lines.append("| 日期 | 版面 | 字数 | 标题 | 归入 C 档原因 |")
        lines.append("|---|---|---:|---|---|")
        for item in report["cited_classified_as_C"]:
            sec_label = f"{item['section_no']} {item['section_name']}".strip()
            lines.append(
                f"| {item['date']} | {sec_label} | {item['word_count']} | {item['title']} | {item['reason']} |"
            )
    else:
        lines.append("无。")

    lines.extend(
        [
            "",
            "> 说明：即便上述极少数跨界文章（如国际视点谈海外过度旅游、200余字简讯）在日常流中被归入 C 档，它们依然完整保存在本地 `articles.sqlite` 核心库中，周度全库聚类与关键词回溯时仍可随时检出。",
            "",
        ]
    )
    BACKTEST_MD_PATH.write_text("\n".join(lines), encoding="utf-8")


def generate_daily_digest(
    conn: sqlite3.Connection,
    target_date: str,
    *,
    include_c_trial: bool = True,
) -> Optional[Path]:
    """生成指定日期的《今日精选清单》Markdown，确保先完成当日分级入库。"""
    target_date = normalize_date(target_date)
    conn.row_factory = sqlite3.Row
    articles = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM articles WHERE date = ? ORDER BY section_no, article_id",
            (target_date,),
        ).fetchall()
    ]
    if not articles:
        return None

    upsert_article_tiers(conn, articles)
    rows = conn.execute(
        """
        SELECT a.*,
               t.tier AS auto_tier,
               t.manual_override,
               COALESCE(t.manual_override, t.tier) AS effective_tier,
               t.score,
               t.reason,
               t.override_note
        FROM articles a
        JOIN article_tiers t ON a.article_id = t.article_id
        WHERE a.date = ?
        ORDER BY t.score DESC, a.section_no ASC, a.article_id ASC
        """,
        (target_date,),
    ).fetchall()

    by_tier: Dict[str, List[sqlite3.Row]] = {"A": [], "B": [], "C": []}
    for r in rows:
        by_tier[r["effective_tier"]].append(r)

    total = len(rows)
    ca, cb, cc = len(by_tier["A"]), len(by_tier["B"]), len(by_tier["C"])
    CURATION_DIR.mkdir(parents=True, exist_ok=True)
    out_path = CURATION_DIR / f"{target_date}-今日精选清单.md"

    lines = [
        f"# {target_date} 《人民日报》今日精选清单",
        "",
        f"- 全期入库：**{total} 篇** ｜ 🅰️ **A 档必读：{ca} 篇** ｜ 🅱️ **B 档备查：{cb} 篇** ｜ 🗄️ **C 档存档：{cc} 篇**",
        f"- Notion 同步范围：**仅 A + B 档（共 {ca + cb} 篇，过滤 {cc} 篇低相关内容）**",
        f"- 日常 AI 研读范围：默认只读 **A 档 {ca} 篇**；周度聚类与历史回溯检索全库 {total} 篇。",
        "",
        "## 一、🅰️ A 档 · 今日必读（公考教研与选题核心层）",
        "",
    ]

    if by_tier["A"]:
        for idx, r in enumerate(by_tier["A"], 1):
            sec = f"第{str(r['section_no'] or '').zfill(2)}版·{(r['section_name'] or '').strip()}"
            md_rel = r["markdown_path"] or ""
            title_text = r["title"]
            if md_rel:
                abs_md = (PROJECT_ROOT / md_rel).resolve()
                title_link = f"[{title_text}](file://{abs_md})"
            elif r["source_url"]:
                title_link = f"[{title_text}]({r['source_url']})"
            else:
                title_link = title_text
            override_tag = f" `人工微调:{r['manual_override']}`" if r["manual_override"] else ""
            note_str = f"（备注：{r['override_note']}）" if r["override_note"] else ""
            lines.append(
                f"{idx}. **{title_link}**（{sec}，{r['word_count']}字，分值 {r['score']}）{override_tag}"
            )
            lines.append(f"   - 入选理由：{r['reason']}{note_str} ｜ `{r['article_id']}`")
    else:
        lines.append("今日无 A 档文章。")

    lines.extend(
        [
            "",
            f"## 二、🅱️ B 档 · 专题备查（仅列标题，共 {cb} 篇，同步 Notion）",
            "",
        ]
    )
    if by_tier["B"]:
        lines.append("| 序号 | 版面 | 字数 | 标题 | 入选理由 | 文章编号 |")
        lines.append("|---:|---|---:|---|---|---|")
        for idx, r in enumerate(by_tier["B"], 1):
            sec = f"{str(r['section_no'] or '').zfill(2)} {(r['section_name'] or '').strip()}".strip()
            override_tag = f"（人工:{r['manual_override']}）" if r["manual_override"] else ""
            lines.append(
                f"| {idx} | {sec} | {r['word_count']} | {r['title']}{override_tag} | {r['reason']} | `{r['article_id']}` |"
            )
    else:
        lines.append("今日无 B 档文章。")

    if include_c_trial:
        lines.extend(
            [
                "",
                f"## 三、🔍 两周试运行核对区：C 档标题快览（共 {cc} 篇，仅留本地不进 Notion）",
                "",
                "> 试运行提示（2026-12-01 ～ 2026-12-15）：请花 30 秒扫一眼下方标题，看是否有你想留作教学素材却被归入 C 档的篇章。",
                "> 如需把某篇调入 A 档或 B 档，告诉我标题或运行：`python3 scripts/curate_people_daily.py --set-tier <文章编号> A`。",
                "",
            ]
        )
        if by_tier["C"]:
            lines.append("| 序号 | 版面 | 字数 | 标题 | 归入 C 档原因 | 文章编号 |")
            lines.append("|---:|---|---:|---|---|---|")
            for idx, r in enumerate(by_tier["C"], 1):
                sec = f"{str(r['section_no'] or '').zfill(2)} {(r['section_name'] or '').strip()}".strip()
                lines.append(
                    f"| {idx} | {sec} | {r['word_count']} | {r['title']} | {r['reason']} | `{r['article_id']}` |"
                )
        else:
            lines.append("今日无 C 档文章。")

    lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    refresh_curation_index(conn)
    return out_path


def refresh_curation_index(conn: sqlite3.Connection) -> Path:
    """刷新 `data/analysis/daily_curation/index.md` 索引页。"""
    CURATION_DIR.mkdir(parents=True, exist_ok=True)
    digest_files = sorted(CURATION_DIR.glob("????-??-??-今日精选清单.md"), reverse=True)
    index_path = CURATION_DIR / "index.md"

    conn.row_factory = sqlite3.Row
    summary_rows = conn.execute(
        """
        SELECT date,
               COUNT(*) AS total,
               SUM(CASE WHEN COALESCE(manual_override, tier)='A' THEN 1 ELSE 0 END) AS a_cnt,
               SUM(CASE WHEN COALESCE(manual_override, tier)='B' THEN 1 ELSE 0 END) AS b_cnt,
               SUM(CASE WHEN COALESCE(manual_override, tier)='C' THEN 1 ELSE 0 END) AS c_cnt,
               SUM(CASE WHEN manual_override IS NOT NULL THEN 1 ELSE 0 END) AS ov_cnt
        FROM article_tiers
        GROUP BY date
        ORDER BY date DESC
        """
    ).fetchall()
    by_date = {r["date"]: r for r in summary_rows}

    lines = [
        "# 人民日报每日精选清单 · 试运行与日常索引",
        "",
        f"- 当前试运行周期：`{TRIAL_START}` ～ `{TRIAL_END}`（共两周，清单附带 C 档标题核对区）",
        f"- 规则版本：`{RULE_VERSION}` ｜ 回测验证报告：[backtest-report.md](file://{BACKTEST_MD_PATH.resolve()})",
        "- 日常模式：全量采集入库 → 自动分 A/B/C 三档 → 日常研读只看 A 档 → Notion 只同步 A+B 档。",
        "",
        "## 已生成精选清单",
        "",
        "| 日期 | 全期篇数 | A 档（必读） | B 档（备查） | C 档（存档） | 人工微调 | 清单入口 |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]

    for fpath in digest_files:
        dt = fpath.name[:10]
        st = by_date.get(dt)
        if st:
            lines.append(
                f"| {dt} | {st['total']} | **{st['a_cnt']}** | {st['b_cnt']} | {st['c_cnt']} | {st['ov_cnt']} | [{fpath.name}](file://{fpath.resolve()}) |"
            )
        else:
            lines.append(f"| {dt} | - | - | - | - | - | [{fpath.name}](file://{fpath.resolve()}) |")

    lines.append("")
    index_path.write_text("\n".join(lines), encoding="utf-8")
    return index_path


def tier_all_articles(db_path: Path) -> Dict[str, int]:
    """对核心库全量文章执行分级并写入 `article_tiers`。"""
    store = ArticleStore(str(db_path))
    try:
        store.conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in store.conn.execute("SELECT * FROM articles ORDER BY date, section_no, article_id")]
        return upsert_article_tiers(store.conn, rows)
    finally:
        store.close()


def main():
    parser = argparse.ArgumentParser(description="人民日报三档自动分级、回测与每日精选清单工具")
    parser.add_argument("--db-path", default=str(PROJECT_ROOT / DEFAULT_DB_PATH), help="SQLite 核心库路径")
    parser.add_argument("--backtest", action="store_true", help="运行历史回测并输出验证报告")
    parser.add_argument("--tier-all", action="store_true", help="为全库所有文章计算并写入三档分级")
    parser.add_argument("--date", help="生成指定日期 YYYY-MM-DD 的今日精选清单")
    parser.add_argument("--start", help="批量生成清单起始日期 YYYY-MM-DD")
    parser.add_argument("--end", help="批量生成清单结束日期 YYYY-MM-DD")
    parser.add_argument("--no-c-list", action="store_true", help="正式转正后隐藏清单中的 C 档标题核对区")
    parser.add_argument(
        "--set-tier",
        nargs=2,
        metavar=("ARTICLE_ID", "TIER"),
        help="人工调整指定文章档位（A/B/C 或 CLEAR 恢复自动分级）",
    )
    parser.add_argument("--note", default="", help="人工微调备注原因")
    args = parser.parse_args()

    db_path = Path(args.db_path)
    if not db_path.exists():
        parser.error(f"未找到核心库：{db_path}")

    if args.backtest:
        report = run_backtest(db_path, write_reports=True)
        m = report["manual_selection_2025_2026"]
        c = report["actually_cited_articles"]
        f = report["full_issues_since_20261023"]
        print(f"回测完成（规则 {report['rule_version']}）：")
        print(f"  历史手选库（{m['total_articles']} 篇）：A+B 召回率 {m['ab_recall_or_share']:.2%}（目标 ≥90%）")
        print(f"  实际引用库（{c['total_articles']} 篇）：A+B 召回率 {c['ab_recall_or_share']:.2%}（目标 ≥95%）")
        print(
            f"  近期全量期次（{f['days']} 天）：日均 A={f['avg_A_per_day']} 篇，B={f['avg_B_per_day']} 篇，C={f['avg_C_per_day']} 篇"
        )
        print(f"  报告已保存：{BACKTEST_MD_PATH}")

    if args.tier_all:
        counts = tier_all_articles(db_path)
        print(f"全库分级写入完成：A={counts['A']}，B={counts['B']}，C={counts['C']}")

    if args.set_tier:
        aid, raw_tier = args.set_tier
        target_tier = None if raw_tier.upper() == "CLEAR" else raw_tier.upper()
        if target_tier is not None and target_tier not in VALID_TIERS:
            parser.error("档位必须是 A、B、C 或 CLEAR")
        store = ArticleStore(str(db_path))
        try:
            result = apply_tier_override(store.conn, aid, target_tier, note=args.note)
            if not result:
                parser.error(f"未找到文章编号：{aid}")
            out = generate_daily_digest(store.conn, result["date"], include_c_trial=not args.no_c_list)
            print(f"已更新 {aid} 档位为 {target_tier or '自动'}，并刷新清单：{out}")
            if result["notion_reset"]:
                print(f"  {result['date']} 的 Notion 同步状态已改回待同步（橙点），请重新同步该日。")
        finally:
            store.close()

    if args.date or args.start or args.end:
        store = ArticleStore(str(db_path))
        try:
            if args.date:
                target_dates = [normalize_date(args.date)]
            else:
                start_d = normalize_date(args.start or FULL_ISSUE_START)
                end_d = normalize_date(args.end or date.today().isoformat())
                target_dates = [
                    r[0]
                    for r in store.conn.execute(
                        "SELECT DISTINCT date FROM articles WHERE date >= ? AND date <= ? ORDER BY date",
                        (start_d, end_d),
                    ).fetchall()
                ]
            for dt in target_dates:
                out = generate_daily_digest(store.conn, dt, include_c_trial=not args.no_c_list)
                if out:
                    print(f"已生成精选清单：{out}")
                else:
                    print(f"指定日期无入库文章：{dt}")
        finally:
            store.close()


if __name__ == "__main__":
    main()
