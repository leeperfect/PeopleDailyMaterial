# 人民日报三档分级与每日精选清单使用说明

更新日期：2026-12-01

## 一、工作方式概览

为兼顾“历史回溯不漏篇”与“日常备课阅读轻量化”，人民日报正式版采用 **全量采集入库 + 自动分 A/B/C 三档 + 按档同步** 的模式：

1. **全量入库（原貌留存）**：每天自动采集整期报纸全部正式文章，存入 `data/raw/`、`data/vault/` 与 `data/core/articles.sqlite`，原始正文和稳定 `article_id` 不做任何删改。
2. **自动分三档（单独存表）**：分级结果保存在核心库的独立表 `article_tiers` 中：
   - **A 档（必读，日均约 18～24 篇）**：评论版、理论版、头版重磅长文、重点调查与评论栏目，以及聚焦基层治理、民生保障、新质生产力、营商环境、法治生态等申论/面试高频主题的深度文章。**日常 AI 分析与选题默认只读这一层。**
   - **B 档（备查，日均约 15～22 篇）**：国内常规政策动态、财经科技、文化教育、读者来信（身边事/建议/反馈）、群众体育等专题补充案例。按主题需要时调取。
   - **C 档（存档，日均约 25～35 篇）**：外事礼仪与国际双边动态、国际专版、纯文艺散文副刊、竞技赛事简讯、无记者署名的机构/企业宣传专稿、图片报道及同日跨版转版重复篇。**仅留本地全库供检索和历史回溯，不同步 Notion。**
3. **Notion 清爽同步与日历标绿**：`sync_to_notion.py` 与 `notion_maintenance.py` 默认只同步 **A、B 两档**；某日 A+B 档全部同步成功后，自动将该日期记入 `data/sync_status.json`，日历选择页上的橙色点随之变为绿色点。

---

## 二、日常查看与两周试运行（2026-12-01 ～ 2026-12-15）

- **总览与每日入口**：`data/analysis/daily_curation/index.md`
- **回测验证报告**：`data/analysis/daily_curation/backtest-report.md`
- **每日精选清单**：`data/analysis/daily_curation/YYYY-MM-DD-今日精选清单.md`

在两周试运行期内，每天生成的《今日精选清单》底部会附带 **“C 档标题快览”**。每天只需花 30 秒扫一眼 C 档标题，确认没有你想留用的教学文章被误归入 C 档即可。

---

## 三、常用操作命令

### 1. 生成指定日期的今日精选清单
（每日自动采集 `collect_people_daily_issue.py` 完成后会自动生成，无需手动运行；如需手动补生成可用：）
```bash
python3 scripts/curate_people_daily.py --date 2026-12-01
```

### 2. 发现误判时一键微调档位
如果发现某篇 C 档文章应该进入 A 档或 B 档（或者某篇 A 档文章想降为 C 档），可直接用文章编号调整，系统会永久记住你的微调（后续自动重跑不会覆盖）并立即刷新当日清单：
```bash
python3 scripts/curate_people_daily.py --set-tier people_daily_20261130_xxxx A --note "申论基层治理好案例"
```
如需恢复某篇文章的自动分级：
```bash
python3 scripts/curate_people_daily.py --set-tier people_daily_20261130_xxxx CLEAR
```

### 3. 按档位检索本地文章
```bash
# 只看某天的 A 档必读文章
python3 scripts/query_articles.py --date 2026-11-30 --tier A --limit 50

# 查看某段时间的 A+B 档文章
python3 scripts/query_articles.py --start 2026-11-24 --end 2026-11-30 --tier A,B --limit 100
```

### 4. 同步 A+B 档到 Notion（并自动将日历橙点变绿点）
```bash
# 先预览（不写入）
python3 scripts/sync_to_notion.py --all --start 2026-11-08 --end 2026-11-30 --dry-run

# 正式同步指定日期或范围（默认只同步 A,B 档）
python3 scripts/sync_to_notion.py 2026-11-30
python3 scripts/sync_to_notion.py --all --start 2026-11-08 --end 2026-11-30
```
（如遇特殊需要想把 C 档也一起同步，可显式加 `--all-tiers`。）

### 5. 两周试运行结束后转正
确认无需再看每日清单末尾的 C 档核对表时，生成清单可加 `--no-c-list`（或告诉我一声，直接把默认开关切换为正式精简版）。
