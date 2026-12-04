"""公考教研总控台后端接口与设置安全掩码回归测试。"""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from modules.article_database import ArticleStore
from modules.editorial_console_ui import render_console_html
from scripts import serve_editorial_console as console_srv


class EditorialConsoleTest(unittest.TestCase):
    def test_access_password_masking_and_clean_ui(self):
        with TemporaryDirectory() as tmp:
            sp = Path(tmp) / "settings.json"
            s1 = console_srv.save_console_settings({"access_password": "my-pass"}, path=sp)
            masked = console_srv.mask_settings_for_client(s1)
            self.assertEqual(masked["access_password"], "********")
            self.assertTrue(masked["has_access_password"])
            self.assertNotIn("hmac_secret", masked)

            # 前端传回 ******** 时不应覆盖真实密码
            s2 = console_srv.save_console_settings({"access_password": "********"}, path=sp)
            self.assertEqual(s2["access_password"], "my-pass")

            # 清空密码
            s3 = console_srv.save_console_settings({"access_password": ""}, path=sp)
            self.assertEqual(s3["access_password"], "")

        html = render_console_html()
        self.assertNotIn("Gmail", html)
        self.assertIn("公网访问密码保护", html)

    def test_console_day_payload_and_reader_detail(self):
        with TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "articles.sqlite"
            store = ArticleStore(str(db_path))
            try:
                store.upsert_article(
                    {
                        "url": "https://paper.people.com.cn/rmrb/pc/content/202612/01/content_1.html",
                        "date": "2026-12-01",
                        "section_no": "05",
                        "section_name": "评论",
                        "title": "治理精度从哪儿来（人民时评）",
                        "content": "基层治理正文。" * 80,
                    }
                )
            finally:
                store.close()

            with patch.object(console_srv, "ARTICLE_DB_PATH", db_path), patch.object(
                console_srv, "load_synced_dates", return_value=set()
            ):
                day = console_srv.get_day_payload("2026-12-01")
                self.assertEqual(day["counts"]["A"], 1)
                aid = day["articles"][0]["article_id"]
                detail = console_srv.get_article_detail(aid)
                self.assertIsNotNone(detail)
                self.assertIn("治理精度", detail["title"])

    def test_console_overview_reads_peopleapp_articles_date_column(self):
        with TemporaryDirectory() as tmp:
            app_db = Path(tmp) / "peopleapp_articles.sqlite"
            store = ArticleStore(str(app_db))
            try:
                store.upsert_article(
                    {
                        "source": "peopleapp_opinion",
                        "url": "https://www.peopleapp.com/column/3001/5001",
                        "date": "2026-12-04",
                        "title": "测试评论",
                        "content": "评论正文。" * 30,
                    }
                )
            finally:
                store.close()

            with (
                patch.object(console_srv, "OPINION_DB_PATH", app_db),
                patch.object(console_srv, "HOTSPOT_DB_PATH", Path(tmp) / "missing_hotspot.sqlite"),
                patch.object(console_srv, "ARTICLE_DB_PATH", Path(tmp) / "missing_pd.sqlite"),
                patch.object(console_srv, "_cached_downloaded_dates", return_value=set()),
                patch.object(console_srv, "load_synced_dates", return_value=set()),
            ):
                overview = console_srv.get_overview_payload()
                self.assertEqual(overview["health"]["peopleapp"]["total"], 1)
                self.assertEqual(overview["health"]["peopleapp"]["latest_date"], "2026-12-04")


if __name__ == "__main__":
    unittest.main()
