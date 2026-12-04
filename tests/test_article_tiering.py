"""人民日报 A/B/C 三档自动分级、人工微调与 Notion 按档同步回归测试。"""
import io
import sqlite3
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from modules.article_database import ArticleStore
from modules.article_tiering import (
    evaluate_article,
    evaluate_articles_batch,
    parse_tiers_arg,
    set_manual_tier_override,
    upsert_article_tiers,
)
from scripts import curate_people_daily as curate
from scripts import sync_to_notion as sync


class ArticleTieringTest(unittest.TestCase):
    def test_rule_classification_and_same_day_continuation_dedup(self):
        a_comment = {
            "article_id": "people_daily_20261130_0501",
            "date": "2026-11-30",
            "section_no": "05",
            "section_name": "评论",
            "title": "治理精度从哪儿来（人民时评）",
            "author": "闫丽",
            "content": "基层治理需要绣花功夫。" * 80,
            "content_hash": "hash_comment",
        }
        c_diplomatic = {
            "article_id": "people_daily_20261130_0301",
            "date": "2026-11-30",
            "section_no": "03",
            "section_name": "要闻",
            "title": "王毅同英国外交大臣通电话",
            "author": "",
            "content": "双方交换意见。" * 20,
            "content_hash": "hash_dip",
        }
        c_corp_ad = {
            "article_id": "people_daily_20261130_1104",
            "date": "2026-11-30",
            "section_no": "11",
            "section_name": "文化",
            "title": "“三角梅”绽放  南方电网深圳供电局保供电技术体系向新图强",
            "author": "",
            "content": "供电服务报道。" * 120,
            "content_hash": "hash_ad",
        }
        p1_lead = {
            "article_id": "people_daily_20261130_0101",
            "date": "2026-11-30",
            "section_no": "01",
            "section_name": "要闻",
            "title": "乌鲁木齐积极探索小区治理新路径",
            "author": "贺勇",
            "content": "基层治理与社区治理实践。" * 120,
            "content_hash": "hash_same",
        }
        p6_dup = {
            **p1_lead,
            "article_id": "people_daily_20261130_0605",
            "section_no": "06",
        }

        self.assertEqual(evaluate_article(a_comment)["tier"], "A")
        self.assertEqual(evaluate_article(c_diplomatic)["tier"], "C")
        self.assertEqual(evaluate_article(c_corp_ad)["tier"], "C")

        batch = dict(
            (art["article_id"], res)
            for art, res in evaluate_articles_batch([p6_dup, p1_lead])
        )
        self.assertEqual(batch["people_daily_20261130_0101"]["tier"], "A")
        self.assertEqual(batch["people_daily_20261130_0605"]["tier"], "C")
        self.assertTrue(batch["people_daily_20261130_0605"]["is_duplicate_continuation"])

    def test_store_tier_filter_manual_override_and_digest(self):
        with TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "core.sqlite"
            store = ArticleStore(str(db_path))
            try:
                art_a = {
                    "url": "https://paper.people.com.cn/rmrb/pc/content/202612/01/content_1.html",
                    "date": "2026-12-01",
                    "section_no": "05",
                    "section_name": "评论",
                    "title": "把民生实事办到群众心坎上（人民时评）",
                    "author": "本报评论员",
                    "content": "基层治理与公共服务持续优化。" * 80,
                }
                art_c = {
                    "url": "https://paper.people.com.cn/rmrb/pc/content/202612/01/content_2.html",
                    "date": "2026-12-01",
                    "section_no": "20",
                    "section_name": "副刊",
                    "title": "冬日山行散记",
                    "author": "张三",
                    "content": "山间松风与雪景。" * 70,
                }
                store.upsert_articles([art_a, art_c])

                # 即使尚未写入 article_tiers，只读连接按档查询也能即时计算分级
                ro = ArticleStore(str(db_path), read_only=True)
                try:
                    ab_rows = ro.get_articles(dates=["2026-12-01"], tiers=("A", "B"))
                    self.assertEqual(len(ab_rows), 1)
                    self.assertIn("人民时评", ab_rows[0]["title"])
                finally:
                    ro.close()

                # 写入分级并对 C 档文章执行人工提档，验证重新分级不会覆盖人工标记
                all_rows = store.get_articles(dates=["2026-12-01"])
                counts = upsert_article_tiers(store.conn, all_rows)
                self.assertEqual(counts, {"A": 1, "B": 0, "C": 1})

                c_id = [r["article_id"] for r in all_rows if "散记" in r["title"]][0]
                self.assertTrue(set_manual_tier_override(store.conn, c_id, "B", note="课堂修辞借用"))
                counts_after_rerun = upsert_article_tiers(store.conn, all_rows)
                self.assertEqual(counts_after_rerun, {"A": 1, "B": 1, "C": 0})

                with patch.object(curate, "CURATION_DIR", Path(tmp) / "curation"):
                    digest = curate.generate_daily_digest(store.conn, "2026-12-01")
                    self.assertIsNotNone(digest)
                    text = digest.read_text(encoding="utf-8")
                    self.assertIn("把民生实事办到群众心坎上", text)
                    self.assertIn("人工:B", text)
            finally:
                store.close()

    def test_sync_to_notion_marks_date_synced_only_when_complete(self):
        self.assertEqual(parse_tiers_arg("a, b"), ("A", "B"))
        articles = [
            {
                "article_id": "people_daily_20261130_1",
                "date": "2026-11-30",
                "title": "基层治理见实效（人民时评）",
                "url": "https://paper.people.com.cn/rmrb/pc/content/202611/30/content_1.html",
                "content": "正文",
            }
        ]
        fake_notion = Mock()
        fake_notion.get_existing_articles.return_value = []
        fake_notion.create_page.return_value = "page_1"

        with patch.multiple(
            sync,
            Config=Mock(),
            setup_logger=Mock(),
            NotionAPI=Mock(return_value=fake_notion),
            load_articles=Mock(return_value=articles),
        ), patch.object(sync, "mark_date_synced") as mark, redirect_stdout(io.StringIO()):
            # dry-run 不标绿
            sync.sync_articles(["2026-11-30"], tiers=("A", "B"), delay=0, dry_run=True)
            mark.assert_not_called()

            # 限量试跑不标绿
            sync.sync_articles(["2026-11-30"], tiers=("A", "B"), limit=1, delay=0, dry_run=False)
            mark.assert_not_called()

            # 完整同步成功则自动标绿日历
            sync.sync_articles(["2026-11-30"], tiers=("A", "B"), delay=0, dry_run=False)
            mark.assert_called_once_with("2026-11-30")

        with patch.object(sys, "argv", ["sync", "2026-11-30", "--dry-run"]), patch.object(
            sync, "sync_articles"
        ) as call:
            sync.main()
            self.assertEqual(call.call_args.kwargs["tiers"], ("A", "B"))


if __name__ == "__main__":
    unittest.main()
