#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
公考教研总控台（Web 服务与 API 后端）。

既可在本机运行预览（默认 http://127.0.0.1:8780），也可直接部署在腾讯云 Ubuntu 小服务器上，
通过手机 / iPad / 电脑浏览器完成：
1. 每日《人民日报》A / B / C 三档审阅、点按调档、全文阅读与一键同步 Notion；
2. 2025—2026 下载与同步绿点/橙点月历查看，缺失日期一键后台补采；
3. 人民日报选题库 + APP 评论热点库统一筛选、标记「待写」与随手备注；
4. 全链路运行状态红绿灯看板、每日 Gmail 早报预览/测试发送与参数设置。
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from collections import deque
from datetime import date, datetime, timedelta
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional
from urllib.parse import parse_qs, urlencode, urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import secrets

from modules.article_database import DEFAULT_DB_PATH, ArticleStore
from modules.article_identity import normalize_date
from modules.article_tiering import apply_tier_override, upsert_article_tiers
from modules.date_selector import get_downloaded_dates, load_synced_dates
from modules.editorial_console_ui import LOGIN_HTML, render_console_html
from scripts.curate_people_daily import generate_daily_digest

SETTINGS_PATH = PROJECT_ROOT / ".local" / "console_settings.json"


def load_console_settings(path: Path = SETTINGS_PATH) -> Dict[str, Any]:
    base: Dict[str, Any] = {
        "access_password": "",
        "hmac_secret": secrets.token_hex(32),
    }
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                base.update(loaded)
        except (OSError, json.JSONDecodeError):
            pass
    if not base.get("hmac_secret"):
        base["hmac_secret"] = secrets.token_hex(32)
        save_console_settings(base, path=path)
    return base


def save_console_settings(updates: Dict[str, Any], path: Path = SETTINGS_PATH) -> Dict[str, Any]:
    current = load_console_settings(path=path) if path.exists() else {
        "access_password": "",
        "hmac_secret": secrets.token_hex(32),
    }
    if "access_password" in updates and updates["access_password"] != "********":
        current["access_password"] = str(updates["access_password"] or "")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return current


def mask_settings_for_client(settings: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "has_access_password": bool(settings.get("access_password")),
        "access_password": "********" if settings.get("access_password") else "",
    }

ARTICLE_DB_PATH = PROJECT_ROOT / DEFAULT_DB_PATH
ASSET_DB_PATH = PROJECT_ROOT / "data" / "core" / "material_assets.sqlite"
HOTSPOT_DB_PATH = PROJECT_ROOT / "data" / "peopleapp_opinion" / "core" / "hotspot_topics.sqlite"
OPINION_DB_PATH = PROJECT_ROOT / "data" / "peopleapp_opinion" / "core" / "articles.sqlite"

_DOWNLOADED_DATES_CACHE: Dict[str, Any] = {"ts": 0.0, "dates": set()}


def _cached_downloaded_dates(ttl_seconds: float = 15.0) -> set[str]:
    now = time.monotonic()
    if now - float(_DOWNLOADED_DATES_CACHE["ts"]) < ttl_seconds and _DOWNLOADED_DATES_CACHE["dates"]:
        return set(_DOWNLOADED_DATES_CACHE["dates"])
    dates = set(get_downloaded_dates())
    _DOWNLOADED_DATES_CACHE["ts"] = now
    _DOWNLOADED_DATES_CACHE["dates"] = dates
    return set(dates)
GOV_LATEST_PATH = PROJECT_ROOT / "data" / "gov_policy" / "reports" / "latest-run.json"
GOV_CATALOG_PATH = PROJECT_ROOT / "data" / "gov_policy" / "catalog.json"
COLLECTION_STATE_PATH = PROJECT_ROOT / "data" / "core" / "people_daily_collection_state.json"


def _connect_sqlite(path: Path, *, read_only: bool = False) -> sqlite3.Connection:
    target = f"{path.resolve().as_uri()}?mode=ro" if read_only else str(path)
    conn = sqlite3.connect(target, uri=read_only, timeout=10)
    conn.row_factory = sqlite3.Row
    if not read_only:
        conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


class BackgroundTaskManager:
    """管理网页触发的后台采集与 Notion 同步任务，实时保留进度日志供前端轮询。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tasks: Dict[str, Dict[str, Any]] = {}
        self._order: Deque[str] = deque(maxlen=25)

    def list_tasks(self) -> List[Dict[str, Any]]:
        with self._lock:
            out = []
            for tid in reversed(self._order):
                t = self._tasks.get(tid)
                if t:
                    out.append(
                        {
                            "id": t["id"],
                            "kind": t["kind"],
                            "title": t["title"],
                            "target_date": t.get("target_date", ""),
                            "status": t["status"],
                            "progress_line": t["progress_line"],
                            "logs": list(t["logs"])[-30:],
                            "started_at": t["started_at"],
                            "finished_at": t["finished_at"],
                            "exit_code": t["exit_code"],
                        }
                    )
            return out

    def find_running(self, kind: str, target_date: str = "") -> Optional[Dict[str, Any]]:
        with self._lock:
            for tid in self._order:
                t = self._tasks.get(tid)
                if t and t["status"] == "running" and t["kind"] == kind and t.get("target_date") == target_date:
                    return dict(t)
        return None

    def start_command_task(
        self,
        *,
        kind: str,
        title: str,
        cmd: List[str],
        target_date: str = "",
    ) -> Dict[str, Any]:
        existing = self.find_running(kind, target_date)
        if existing:
            return existing

        task_id = f"task_{uuid.uuid4().hex[:8]}"
        record: Dict[str, Any] = {
            "id": task_id,
            "kind": kind,
            "title": title,
            "target_date": target_date,
            "status": "running",
            "progress_line": "任务已启动，正在准备…",
            "logs": deque(maxlen=120),
            "started_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "finished_at": "",
            "exit_code": None,
        }
        with self._lock:
            self._tasks[task_id] = record
            self._order.append(task_id)

        thread = threading.Thread(
            target=self._run_subprocess,
            args=(task_id, cmd),
            daemon=True,
        )
        thread.start()
        return {k: v for k, v in record.items() if k != "logs"}

    def _run_subprocess(self, task_id: str, cmd: List[str]) -> None:
        env = dict(os.environ)
        env["PYTHONUNBUFFERED"] = "1"
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(PROJECT_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env=env,
            )
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                line = raw_line.rstrip()
                if not line:
                    continue
                # 过滤底层 httpx 冗长请求日志，只把干净进度展示给老师
                if " - httpx - INFO - HTTP Request:" in line:
                    continue
                with self._lock:
                    t = self._tasks[task_id]
                    t["logs"].append(line)
                    t["progress_line"] = line[:120]
            code = proc.wait()
            with self._lock:
                t = self._tasks[task_id]
                t["exit_code"] = code
                t["finished_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if code == 0:
                    t["status"] = "succeeded"
                    t["progress_line"] = "✅ 已完成：" + (t["progress_line"] or t["title"])
                else:
                    t["status"] = "failed"
                    t["progress_line"] = f"❌ 执行中断（退出码 {code}）：{t['progress_line']}"
        except Exception as exc:
            with self._lock:
                t = self._tasks[task_id]
                t["status"] = "failed"
                t["exit_code"] = -1
                t["finished_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                t["progress_line"] = f"❌ 启动失败：{exc}"


TASKS = BackgroundTaskManager()


def get_overview_payload() -> Dict[str, Any]:
    synced_dates = load_synced_dates()
    downloaded_dates = _cached_downloaded_dates()

    date_counts: Dict[str, Dict[str, int]] = {}
    total_articles = 0
    latest_date = ""
    earliest_date = ""

    if ARTICLE_DB_PATH.exists():
        conn = _connect_sqlite(ARTICLE_DB_PATH, read_only=True)
        try:
            row = conn.execute("SELECT COUNT(*) AS c, MIN(date) AS mn, MAX(date) AS mx FROM articles").fetchone()
            total_articles = int(row["c"] or 0)
            earliest_date = row["mn"] or ""
            latest_date = row["mx"] or ""

            has_tiers = bool(
                conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='article_tiers'").fetchone()
            )
            if has_tiers:
                for r in conn.execute(
                    """
                    SELECT a.date,
                           COUNT(*) AS total,
                           SUM(CASE WHEN COALESCE(t.manual_override, t.tier)='A' THEN 1 ELSE 0 END) AS a_cnt,
                           SUM(CASE WHEN COALESCE(t.manual_override, t.tier)='B' THEN 1 ELSE 0 END) AS b_cnt,
                           SUM(CASE WHEN COALESCE(t.manual_override, t.tier)='C' THEN 1 ELSE 0 END) AS c_cnt
                    FROM articles a
                    LEFT JOIN article_tiers t ON t.article_id = a.article_id
                    WHERE a.date >= '2025-01-01'
                    GROUP BY a.date
                    """
                ):
                    date_counts[r["date"]] = {
                        "total": int(r["total"] or 0),
                        "A": int(r["a_cnt"] or 0),
                        "B": int(r["b_cnt"] or 0),
                        "C": int(r["c_cnt"] or 0),
                    }
                    downloaded_dates.add(r["date"])
        finally:
            conn.close()

    today_str = date.today().isoformat()
    recent_missing: List[str] = []
    if earliest_date:
        # 检查最近 30 天内尚未入库的日期（包括今天）
        cursor_day = date.today() - timedelta(days=29)
        while cursor_day <= date.today():
            ds = cursor_day.isoformat()
            if ds not in date_counts:
                recent_missing.append(ds)
            cursor_day += timedelta(days=1)

    unsynced_2025_plus = sorted(d for d in (downloaded_dates - synced_dates) if d >= "2025-01-01")

    # APP 评论库与国务院政策库状态
    app_info: Dict[str, Any] = {"latest_date": "-", "total": 0}
    if OPINION_DB_PATH.exists():
        try:
            with _connect_sqlite(OPINION_DB_PATH, read_only=True) as oconn:
                r = oconn.execute("SELECT COUNT(*) AS c, MAX(date) AS mx FROM articles").fetchone()
                app_info = {"latest_date": r["mx"] or "-", "total": int(r["c"] or 0)}
        except sqlite3.Error:
            pass
    if HOTSPOT_DB_PATH.exists():
        try:
            with _connect_sqlite(HOTSPOT_DB_PATH, read_only=True) as hconn:
                r = hconn.execute("SELECT COUNT(*) AS c, MAX(end_date) AS mx FROM hotspot_topics").fetchone()
                app_info["topic_count"] = int(r["c"] or 0)
                if app_info["total"] == 0:
                    app_info["latest_date"] = r["mx"] or "-"
                    app_info["total"] = int(r["c"] or 0)
        except sqlite3.Error:
            pass

    gov_info = {"latest_date": "-", "total": 0}
    if GOV_CATALOG_PATH.exists():
        try:
            cat = json.loads(GOV_CATALOG_PATH.read_text(encoding="utf-8"))
            if isinstance(cat, list):
                items = cat
            elif isinstance(cat, dict) and "items" in cat and isinstance(cat["items"], list):
                items = cat["items"]
            elif isinstance(cat, dict):
                items = list(cat.values())
            else:
                items = []
            dates = [str(x.get("published_date") or x.get("date") or "") for x in items if isinstance(x, dict) and (x.get("published_date") or x.get("date"))]
            gov_info = {"latest_date": max(dates) if dates else "-", "total": len(items)}
        except Exception:
            pass

    return {
        "today": today_str,
        "latest_date": latest_date or today_str,
        "earliest_date": earliest_date,
        "total_articles": total_articles,
        "synced_dates": sorted(d for d in synced_dates if d >= "2025-01-01"),
        "downloaded_dates": sorted(d for d in downloaded_dates if d >= "2025-01-01"),
        "unsynced_dates": unsynced_2025_plus,
        "recent_missing_dates": recent_missing,
        "date_counts": date_counts,
        "health": {
            "people_daily": {
                "latest_date": latest_date or "-",
                "total": total_articles,
                "today_ready": today_str in date_counts,
                "missing_recent": recent_missing,
            },
            "notion": {
                "synced_count": len([d for d in synced_dates if d >= "2025-01-01"]),
                "pending_count": len(unsynced_2025_plus),
                "pending_dates": unsynced_2025_plus,
            },
            "peopleapp": app_info,
            "gov_policy": gov_info,
        },
        "tasks": TASKS.list_tasks(),
    }


def get_day_payload(target_date: str) -> Dict[str, Any]:
    target_date = normalize_date(target_date)
    synced_dates = load_synced_dates()
    is_synced = target_date in synced_dates

    if not ARTICLE_DB_PATH.exists():
        return {"date": target_date, "is_synced": is_synced, "articles": [], "counts": {"A": 0, "B": 0, "C": 0, "total": 0}}

    store = ArticleStore(str(ARTICLE_DB_PATH))
    try:
        raw_rows = [
            dict(r)
            for r in store.conn.execute(
                "SELECT * FROM articles WHERE date = ? ORDER BY section_no, article_id",
                (target_date,),
            ).fetchall()
        ]
        if raw_rows:
            missing_tier = store.conn.execute(
                """
                SELECT COUNT(*) FROM articles a
                LEFT JOIN article_tiers t ON t.article_id = a.article_id
                WHERE a.date = ? AND t.article_id IS NULL
                """,
                (target_date,),
            ).fetchone()[0]
            if missing_tier:
                upsert_article_tiers(store.conn, raw_rows)

        rows = store.conn.execute(
            """
            SELECT a.article_id, a.date, a.section_no, a.section_name, a.title, a.author,
                   a.word_count, a.source_url, a.summary, a.category,
                   t.tier AS auto_tier, t.manual_override,
                   COALESCE(t.manual_override, t.tier, 'B') AS effective_tier,
                   COALESCE(t.score, 50) AS score,
                   COALESCE(t.reason, '') AS reason,
                   COALESCE(t.override_note, '') AS override_note
            FROM articles a
            LEFT JOIN article_tiers t ON t.article_id = a.article_id
            WHERE a.date = ?
            ORDER BY
                CASE COALESCE(t.manual_override, t.tier, 'B') WHEN 'A' THEN 1 WHEN 'B' THEN 2 ELSE 3 END,
                COALESCE(t.score, 50) DESC,
                a.section_no ASC,
                a.article_id ASC
            """,
            (target_date,),
        ).fetchall()
    finally:
        store.close()

    articles = []
    counts = {"A": 0, "B": 0, "C": 0, "total": 0}
    for r in rows:
        item = dict(r)
        tier = item["effective_tier"]
        counts[tier] = counts.get(tier, 0) + 1
        counts["total"] += 1
        articles.append(item)

    # 相邻可用日期导航
    prev_date = next_date = ""
    if ARTICLE_DB_PATH.exists():
        with _connect_sqlite(ARTICLE_DB_PATH, read_only=True) as rconn:
            pr = rconn.execute("SELECT MAX(date) FROM articles WHERE date < ?", (target_date,)).fetchone()
            nr = rconn.execute("SELECT MIN(date) FROM articles WHERE date > ?", (target_date,)).fetchone()
            prev_date = pr[0] or ""
            next_date = nr[0] or ""

    return {
        "date": target_date,
        "prev_date": prev_date,
        "next_date": next_date,
        "is_synced": is_synced,
        "counts": counts,
        "articles": articles,
    }


def get_article_detail(article_id: str) -> Optional[Dict[str, Any]]:
    if not ARTICLE_DB_PATH.exists():
        return None
    with _connect_sqlite(ARTICLE_DB_PATH, read_only=True) as conn:
        row = conn.execute(
            """
            SELECT a.*,
                   t.tier AS auto_tier,
                   t.manual_override,
                   COALESCE(t.manual_override, t.tier, 'B') AS effective_tier,
                   COALESCE(t.score, 50) AS score,
                   COALESCE(t.reason, '') AS reason,
                   COALESCE(t.override_note, '') AS override_note
            FROM articles a
            LEFT JOIN article_tiers t ON t.article_id = a.article_id
            WHERE a.article_id = ?
            """,
            (article_id,),
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        try:
            data["keywords"] = json.loads(data.pop("keywords_json", "[]") or "[]")
        except Exception:
            data["keywords"] = []
        data.pop("related_titles_json", None)
        return data


def get_ideas_payload() -> Dict[str, Any]:
    pd_ideas: List[Dict[str, Any]] = []
    support_ids: set[str] = set()

    if ASSET_DB_PATH.exists():
        with _connect_sqlite(ASSET_DB_PATH, read_only=True) as conn:
            has_notes = bool(
                conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='content_idea_notes'").fetchone()
            )
            sql = (
                """
                SELECT i.*, COALESCE(n.selected, 0) AS selected, COALESCE(n.user_note, '') AS user_note
                FROM content_ideas i
                LEFT JOIN content_idea_notes n ON n.idea_id = i.idea_id
                ORDER BY
                    COALESCE(n.selected, 0) DESC,
                    CASE i.priority WHEN 'S' THEN 1 WHEN 'A' THEN 2 WHEN 'B' THEN 3 ELSE 4 END,
                    i.date DESC
                """
                if has_notes
                else "SELECT *, 0 AS selected, '' AS user_note FROM content_ideas ORDER BY date DESC"
            )
            for r in conn.execute(sql):
                try:
                    sids = json.loads(r["support_article_ids_json"] or "[]")
                except Exception:
                    sids = []
                try:
                    outline = json.loads(r["outline_json"] or "[]")
                except Exception:
                    outline = []
                support_ids.update(sids)
                pd_ideas.append(
                    {
                        "id": r["idea_id"],
                        "source": "people_daily",
                        "source_label": "人民日报选题",
                        "date": r["date"] or "",
                        "title": r["title"] or "",
                        "angle": r["angle"] or "",
                        "status": r["status"] or "备选",
                        "priority": r["priority"] or "B",
                        "selected": bool(r["selected"]),
                        "note": r["user_note"] or "",
                        "support_ids": sids,
                        "outline": outline if isinstance(outline, list) else [],
                    }
                )

    title_map: Dict[str, Dict[str, str]] = {}
    if support_ids and ARTICLE_DB_PATH.exists():
        ids_list = sorted(support_ids)
        with _connect_sqlite(ARTICLE_DB_PATH, read_only=True) as aconn:
            for offset in range(0, len(ids_list), 400):
                batch = ids_list[offset : offset + 400]
                ph = ",".join("?" for _ in batch)
                for row in aconn.execute(
                    f"SELECT article_id, date, title, section_name FROM articles WHERE article_id IN ({ph})",
                    batch,
                ):
                    title_map[row["article_id"]] = {
                        "article_id": row["article_id"],
                        "date": row["date"] or "",
                        "title": row["title"] or row["article_id"],
                        "section_name": (row["section_name"] or "").strip(),
                    }

    for item in pd_ideas:
        item["supports"] = [
            title_map.get(aid, {"article_id": aid, "date": "", "title": aid, "section_name": ""})
            for aid in item.pop("support_ids", [])
        ]

    hotspots: List[Dict[str, Any]] = []
    if HOTSPOT_DB_PATH.exists():
        with _connect_sqlite(HOTSPOT_DB_PATH, read_only=True) as hconn:
            art_by_topic: Dict[str, List[Dict[str, str]]] = {}
            for ar in hconn.execute("SELECT * FROM hotspot_topic_articles ORDER BY date DESC"):
                art_by_topic.setdefault(ar["topic_id"], []).append(
                    {
                        "article_id": ar["article_id"] or "",
                        "date": ar["date"] or "",
                        "title": ar["title"] or "",
                        "source_name": ar["source_name"] or "",
                        "url": ar["url"] or "",
                    }
                )
            for r in hconn.execute(
                """
                SELECT * FROM hotspot_topics
                ORDER BY
                    COALESCE(selected, 0) DESC,
                    CASE priority WHEN 'S' THEN 1 WHEN 'A' THEN 2 WHEN 'B' THEN 3 ELSE 4 END,
                    end_date DESC
                """
            ):
                hotspots.append(
                    {
                        "id": r["topic_id"],
                        "source": "hotspot",
                        "source_label": "APP评论热点",
                        "date": r["end_date"] or "",
                        "title": r["topic"] or "",
                        "angle": r["angle"] or r["ai_brief"] or "",
                        "category": r["category"] or "",
                        "status": r["status"] or "热点",
                        "priority": r["priority"] or "B",
                        "selected": bool(r["selected"]),
                        "note": r["manual_note"] or "",
                        "article_count": int(r["article_count"] or 0),
                        "supports": art_by_topic.get(r["topic_id"], [])[:6],
                    }
                )

    return {
        "people_daily_ideas": pd_ideas,
        "hotspot_topics": hotspots,
    }


def update_idea_record(payload: Dict[str, Any]) -> Dict[str, Any]:
    source = payload.get("source")
    item_id = str(payload.get("id") or "").strip()
    if not item_id:
        raise ValueError("缺少选题 ID")

    now = datetime.now().isoformat(timespec="seconds")
    if source == "people_daily":
        if not ASSET_DB_PATH.exists():
            raise FileNotFoundError("未找到选题数据库")
        with _connect_sqlite(ASSET_DB_PATH) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS content_idea_notes (
                    idea_id TEXT PRIMARY KEY,
                    selected INTEGER NOT NULL DEFAULT 0,
                    user_note TEXT,
                    updated_at TEXT NOT NULL
                )
                """
            )
            if "status" in payload or "priority" in payload:
                cur = conn.execute("SELECT status, priority FROM content_ideas WHERE idea_id = ?", (item_id,)).fetchone()
                if not cur:
                    raise ValueError(f"未找到选题：{item_id}")
                new_status = payload.get("status") or cur["status"]
                new_prio = payload.get("priority") or cur["priority"]
                conn.execute(
                    "UPDATE content_ideas SET status = ?, priority = ?, updated_at = ? WHERE idea_id = ?",
                    (new_status, new_prio, now, item_id),
                )
            if "selected" in payload or "note" in payload:
                nrow = conn.execute(
                    "SELECT selected, user_note FROM content_idea_notes WHERE idea_id = ?",
                    (item_id,),
                ).fetchone()
                sel = int(bool(payload["selected"])) if "selected" in payload else (int(nrow["selected"]) if nrow else 0)
                note = str(payload["note"]) if "note" in payload else (nrow["user_note"] if nrow else "")
                conn.execute(
                    """
                    INSERT INTO content_idea_notes(idea_id, selected, user_note, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(idea_id) DO UPDATE SET
                        selected = excluded.selected,
                        user_note = excluded.user_note,
                        updated_at = excluded.updated_at
                    """,
                    (item_id, sel, note, now),
                )
            conn.commit()
        return {"ok": True}

    if source == "hotspot":
        if not HOTSPOT_DB_PATH.exists():
            raise FileNotFoundError("未找到 APP 热点数据库")
        with _connect_sqlite(HOTSPOT_DB_PATH) as conn:
            row = conn.execute("SELECT selected, manual_note, status, priority FROM hotspot_topics WHERE topic_id = ?", (item_id,)).fetchone()
            if not row:
                raise ValueError(f"未找到热点：{item_id}")
            sel = int(bool(payload["selected"])) if "selected" in payload else int(row["selected"] or 0)
            note = str(payload["note"]) if "note" in payload else (row["manual_note"] or "")
            status = str(payload.get("status") or row["status"] or "热点")
            prio = str(payload.get("priority") or row["priority"] or "B")
            conn.execute(
                """
                UPDATE hotspot_topics
                SET selected = ?, manual_note = ?, status = ?, priority = ?, updated_at = ?
                WHERE topic_id = ?
                """,
                (sel, note, status, prio, now, item_id),
            )
            conn.commit()
        return {"ok": True}

    raise ValueError(f"不支持的选题来源：{source}")


def trigger_notion_sync_task(target_date: str) -> Dict[str, Any]:
    target_date = normalize_date(target_date)
    return TASKS.start_command_task(
        kind="sync_notion",
        title=f"同步 {target_date} A+B 档到 Notion",
        cmd=[sys.executable, "scripts/sync_to_notion.py", target_date, "--tiers", "A,B"],
        target_date=target_date,
    )


def trigger_collect_issue_task(target_date: str) -> Dict[str, Any]:
    target_date = normalize_date(target_date)
    return TASKS.start_command_task(
        kind="collect_issue",
        title=f"采集 {target_date} 《人民日报》整期并自动分级",
        cmd=[sys.executable, "scripts/collect_people_daily_issue.py", "--date", target_date],
        target_date=target_date,
    )


def _session_token(settings: Dict[str, Any]) -> str:
    pwd = settings.get("access_password") or ""
    secret = settings.get("hmac_secret") or "console"
    return hmac.new(secret.encode("utf-8"), f"session:{pwd}".encode("utf-8"), hashlib.sha256).hexdigest()[:32]


PROXY_HEADERS = ("X-Forwarded-For", "X-Real-IP", "Forwarded", "X-Forwarded-Proto")


def _cookie_header(settings: Dict[str, Any], secure: bool) -> str:
    flags = "Path=/; HttpOnly; Max-Age=2592000; SameSite=Lax"
    if secure:
        flags += "; Secure"
    return f"agy_console_auth={_session_token(settings)}; {flags}"


class ConsoleRequestHandler(BaseHTTPRequestHandler):
    # 仅本机预览模式信任本机访问；服务器模式（--server-mode）一律要求密码。
    trust_loopback = True

    def log_message(self, fmt: str, *args: Any) -> None:
        pass

    def _via_proxy(self) -> bool:
        return any(self.headers.get(h) for h in PROXY_HEADERS)

    def _is_https(self) -> bool:
        return (self.headers.get("X-Forwarded-Proto") or "").lower() == "https"

    def _is_authenticated(self) -> bool:
        settings = load_console_settings()
        pwd = settings.get("access_password") or ""
        client_ip = self.client_address[0] if self.client_address else ""
        loopback = client_ip in ("127.0.0.1", "::1") and not self._via_proxy()
        if self.trust_loopback and loopback:
            return True
        if not pwd:
            # 未设置密码时只允许本机预览模式访问，绝不对外放行。
            return self.trust_loopback and loopback
        raw_cookie = self.headers.get("Cookie", "")
        cookie = SimpleCookie()
        cookie.load(raw_cookie)
        morsel = cookie.get("agy_console_auth")
        if not morsel:
            return False
        return hmac.compare_digest(morsel.value, _session_token(settings))

    def _send_json(self, data: Any, status: int = 200, extra_headers: Optional[Dict[str, str]] = None) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html_text: str, status: int = 200, extra_headers: Optional[Dict[str, str]] = None) -> None:
        body = html_text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        return json.loads(raw or "{}")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/login":
            self._send_html(LOGIN_HTML)
            return

        if not self._is_authenticated():
            if path.startswith("/api/"):
                self._send_json({"error": "未登录或会话已过期"}, status=401)
            else:
                self._send_html(LOGIN_HTML, status=401)
            return

        try:
            if path == "/":
                self._send_html(render_console_html())
            elif path == "/api/overview":
                self._send_json(get_overview_payload())
            elif path == "/api/day":
                dt = (qs.get("date") or [""])[0].strip()
                if not dt:
                    ov = get_overview_payload()
                    dt = ov["latest_date"]
                self._send_json(get_day_payload(dt))
            elif path == "/api/article":
                aid = (qs.get("id") or [""])[0].strip()
                detail = get_article_detail(aid)
                if not detail:
                    self._send_json({"error": "未找到该文章"}, status=404)
                else:
                    self._send_json(detail)
            elif path == "/api/ideas":
                self._send_json(get_ideas_payload())
            elif path == "/api/tasks":
                self._send_json({"tasks": TASKS.list_tasks()})
            elif path == "/api/settings":
                self._send_json(mask_settings_for_client(load_console_settings()))
            else:
                self._send_json({"error": "Not found"}, status=404)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/login":
            body = self._read_json_body()
            settings = load_console_settings()
            expected = settings.get("access_password") or ""
            given = str(body.get("password") or "")
            if expected and hmac.compare_digest(given, expected):
                self._send_json({"ok": True}, extra_headers={"Set-Cookie": _cookie_header(settings, self._is_https())})
            else:
                self._send_json({"error": "访问密码不正确"}, status=403)
            return

        if not self._is_authenticated():
            self._send_json({"error": "未登录"}, status=401)
            return

        try:
            body = self._read_json_body()
            if path == "/api/article/tier":
                aid = str(body.get("article_id") or "").strip()
                raw_tier = str(body.get("tier") or "").strip().upper()
                note = str(body.get("note") or "").strip()
                target_tier = None if raw_tier == "CLEAR" else raw_tier
                store = ArticleStore(str(ARTICLE_DB_PATH))
                try:
                    result = apply_tier_override(store.conn, aid, target_tier, note=note)
                    if not result:
                        self._send_json({"error": f"未找到文章：{aid}"}, status=404)
                        return
                    dt = result["date"]
                    if dt:
                        generate_daily_digest(store.conn, dt)
                finally:
                    store.close()
                self._send_json({
                    "ok": True,
                    "notion_reset": result["notion_reset"],
                    "day": get_day_payload(dt) if dt else None,
                })

            elif path == "/api/ideas/update":
                self._send_json(update_idea_record(body))

            elif path == "/api/tasks/sync-notion":
                dt = str(body.get("date") or "").strip()
                if not dt:
                    self._send_json({"error": "请指定要同步的日期"}, status=400)
                    return
                task = trigger_notion_sync_task(dt)
                self._send_json({"ok": True, "task": task})

            elif path == "/api/tasks/collect-issue":
                dt = str(body.get("date") or "").strip()
                if not dt:
                    self._send_json({"error": "请指定要采集的日期"}, status=400)
                    return
                task = trigger_collect_issue_task(dt)
                self._send_json({"ok": True, "task": task})

            elif path == "/api/settings":
                saved = save_console_settings(body)
                self._send_json({"ok": True, "settings": mask_settings_for_client(saved)})

            else:
                self._send_json({"error": "Not found"}, status=404)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=400)


def main() -> None:
    parser = argparse.ArgumentParser(description="启动公考教研总控台网页服务")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址（本地默认 127.0.0.1，服务器用 0.0.0.0）")
    parser.add_argument("--port", type=int, default=8780, help="监听端口（默认 8780）")
    parser.add_argument("--no-browser", action="store_true", help="启动时不自动打开浏览器")
    parser.add_argument("--server-mode", action="store_true",
                        help="服务器部署模式：不信任本机访问，必须先设置访问密码")
    args = parser.parse_args()

    settings = load_console_settings()
    server_mode = args.server_mode or args.host not in ("127.0.0.1", "localhost", "::1")
    if server_mode:
        ConsoleRequestHandler.trust_loopback = False
        if not settings.get("access_password"):
            parser.error("服务器模式必须先设置访问密码：在本机网页「运行状态」页设置，或写入 .local/console_settings.json")
    server = ThreadingHTTPServer((args.host, args.port), ConsoleRequestHandler)
    server.daemon_threads = True
    display_host = "127.0.0.1" if args.host == "0.0.0.0" else args.host
    url = f"http://{display_host}:{args.port}"
    print(f"🌐 公考教研总控台已启动: {url}", flush=True)
    if not args.no_browser and args.host == "127.0.0.1":
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n总控台已停止。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
