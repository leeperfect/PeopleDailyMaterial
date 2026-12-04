# AI 项目规则

你正在协助一名公务员培训师维护资料型项目。用户不是程序员，所有说明要尽量用“资料、检索、同步、归档、教学输出”的语言解释。

## 项目定位

**人民日报素材库**：抓取人民日报文章，沉淀为本地核心数据库、Obsidian 阅读视图、教研素材卡、公众号成品稿，并按需要同步到 Notion。

本项目的核心原则：

- `raw` 是事实留存，不轻易改。
- `core` 是机器检索和同步合同。
- `vault` 是人看的阅读视图。
- `analysis` 是教研分析和出品过程。
- `articles/人民日报系列`、`articles/热点系列` 和 `articles/申论方法系列` 是三类当前成品稿入口。
- `articles/往期文章` 是已发表文章的人工归档入口，内部按系列继续分类。
- `media` 是图片、课件、音视频等本地多媒体资产库，由网盘同步，不进 GitHub。
- Notion 是外部分发视图，不是本地唯一事实源。

## 当前有效结构

- `main.py`：抓取人民日报文章的主入口。
- `console.py` / `idea_magazine.py` / `hotspot_magazine.py` / `hotspot_teaching_daily.py`：公考教研总控台与三个专题工作台的本地快速启动入口。
- `modules/`：抓取、解析、处理、三级分档、Notion 同步、数据库、文章身份等功能模块。
- `scripts/`：每日采集、数据库维护、查询、Notion/妙搭同步、公众号与今日头条草稿工作流等脚本。
- `data/raw/`：原始抓取 JSON 与版面原页，事实留存层。
- `data/processed/`：兼容旧流程的处理结果。
- `data/core/`：SQLite 核心库（含 `article_tiers` 三档评分），稳定文章 ID 和素材资产库。
- `data/vault/`：Obsidian 阅读视图，适合人工浏览和教研标注。
- `data/source/`：《马江博·政经参考》、十五五规划纲要等选题与分析视角参考资料。
- `data/topics/`：人民日报系列 2.0 母题活页母库（母题总框架、增量素材活页、考场武器库、专辑排期），支撑后期增量迭代与商业化打包交付。
- `data/gov_policy/`：中国政府网国务院最新政策原文库与目录索引。
- `data/peopleapp_opinion/`：人民日报 APP 评论独立库、热点聚类库与妙搭快照。
- `data/hotspot_teaching/`：热点教学日报数据库、100+ 套试讲课包、离线讲义与妙搭站点。
- `data/analysis/`：教研复盘、每日精选清单（`daily_curation/`）、选题拆解、文案、讲稿、视觉 brief。
- `data/xiaohongshu/`：小红书卡片脚本的集中入口，编号与对应公众号成稿保持一致。
- `data/data_analysis/`：自媒体后台原始数据、拆分明细、每期详细运营报告和长期运营总览，供老师直接查看。
- `data/articles/人民日报系列/`：当前可编辑、待发布的人民日报选题文章。
- `data/articles/热点系列/`：当前可编辑、待发布的热点分析文章。
- `data/articles/申论方法系列/`：当前可编辑、待发布的申论写作方法文章（2026-11-18 立为正式第三系列）。
- `data/articles/往期文章/人民日报系列/`：已发表的人民日报选题文章。
- `data/articles/往期文章/热点系列/`：已发表的热点分析文章。
- `data/articles/文章索引.md`：各系列及其往期归档的统一查找入口。
- `data/articles/原稿归档/`：被润色版取代的原稿留档；文件名含 `【R】` 或 `-r` 的润色版是权威版，索引和引用一律指向权威版。
- `data/exports/`：JSON/CSV/Notion 等外部同步或分发产物。
- `media/`：小红书图片、公众号配图、课件、视频、音频、压缩包等非文本资产。真实文件不进入 GitHub，只通过网盘同步；GitHub 只保留 `media/_index.md` 索引。
- `docs/`：数据库说明、内容生产流程、项目规范。
- `tests/`：自动检查。

不要把已经清掉的空占位目录当成当前结构重新创建，例如 `data/index/`、`data/manifests/`、`data/checkpoints/`，除非后续确实有脚本需要它们（`data/checkpoints/` 会由断点续传模块在运行时自动创建）。注意：`data/source/` 现存放《马江博·政经参考（2025）》《马江博·政经参考（2026）》和十五五规划纲要 PDF 等选题与分析视角参考资料，是有效内容，不属于空占位目录，不要删除。

## 数据和同步规则

- 人民日报 App 热点抓取完成后，默认立即同步到独立 Notion 评论库；只有用户明确要求“只抓取、不同步”时才跳过 Notion 同步。

- 不要把标题当唯一标识。涉及文章去重、同步、更新时，优先使用 `article_id` / `Article ID`。
- Notion 数据库已经有 `Article ID` 字段；同步、补齐、清理重复页时优先围绕这个字段判断。人民日报文章入库后自动评定 A（必读）/ B（备查）/ C（简讯留存）三档，Notion 同步与维护默认只同步 A、B 两档（C 档仅留本地核心库，确需全量时显式加 `--all-tiers`）。
- 公众号选题统一进入 `data/core/material_assets.sqlite` 的 `content_ideas` 表；面向用户查看的总表是 `data/articles/选题库.md`，由 `scripts/export_content_ideas.py` 生成。
- 公众号要服务日更，筛选选题时允许同一母题拆成多个不同角度和切入点，只要每个切口都有独立表达价值、明确读者收益，并且至少有 3 篇人民日报文章支撑。
- 每次形成新选题前，必须同时参考 `data/data_analysis/overview.md`、最新运营报告和既有选题库：既不能遗漏当下人民日报持续关注的政策热点，也要根据历史阅读、推荐、分享、收藏和长尾表现判断传播潜力。优先采用“考试高频母题 + 明确读者收益 + 纠正常见误区”的表达，但不能只换标题不换切口。
- 以后梳理日报、周报、月报或政经参考补充选题时，一旦形成符合标准的新选题，默认直接写入 `content_ideas` 并刷新 `data/articles/选题库.md` 和 `data/exports/content_ideas.csv`，不再等待用户二次确认。
- 以后做周度或阶段性选题，默认从 `data/core/articles.sqlite` 全库调取文章并进行主题聚类、历史回溯和来源核验，不再把前一周文章当作唯一范围；前一周文章主要用于识别新增热点、政策变化和可续写线索。
- 选题可以是一篇独立核心主题，也可以设计成连续系列。设计系列时，要参考人民日报原有栏目、连续报道、标题括注和同主题文章群；系列中的每一篇都必须有独立读者问题、独立分析框架，并分别满足至少 3 篇人民日报文章支撑，不能把同一篇文章只换标题拆成多篇。
- 排查重复时除查看 `content_ideas` 的状态外，还要同步核对 `data/articles/文章索引.md` 和成品稿目录，避免因选题状态未及时回写而重复安排已经成稿或发表的文章。
- 本地 HTML 选题工作台由 `scripts/serve_idea_magazine.py` 启动，读取 `content_ideas`，并把精筛、备注等人工操作写入 `content_idea_notes`。
- 妙搭“人民日报选题工作台”是选题库的只读网页副本，本地 `data/core/material_assets.sqlite` 仍是唯一事实源。每次日报、周报、月报或政经参考选题梳理完成并刷新 `data/articles/选题库.md`、`data/exports/content_ideas.csv` 后，必须继续运行 `python3 scripts/sync_idea_magazine_to_miaoda.py` 覆盖发布同一个妙搭地址；同步失败要明确说明，不能把只刷新本地文件当作完成。常用的 `scripts/refine_content_ideas.py` 和 `scripts/export_content_ideas.py` 在已有妙搭配置时会自动执行这一步。
- 妙搭“APP 评论热点选题工作台”是 `data/peopleapp_opinion/core/hotspot_topics.sqlite` 的只读网页副本。每次 APP 评论热点梳理完成后，必须继续运行 `python3 scripts/sync_hotspot_magazine_to_miaoda.py` 覆盖更新同一个网页地址；`scripts/update_peopleapp_opinion_topic_library.py` 在已有妙搭配置时会自动同步，因此每日 APP 评论采集流程也会自动刷新该网页。同步失败要明确说明，不能把只刷新本地热点总库当作完成。
- 自媒体运营数据统一放在 `data/data_analysis/`。其中原始后台表进 `raw/`，CSV 等拆分结果进 `exports/`，分析结果进 `reports/`，长期数据链更新 `overview.md`。
- 每次用户提供新的自媒体后台数据后，必须生成一份对应批次的详细运营数据分析报告，并与上一批比较；不能只生成导入说明或只做当期孤立分析。
- 每次自媒体数据导入后必须同步更新长期运营总览，连续观察新增日期、新文章、同篇文章长尾、渠道变化和滚动周期趋势。
- 非文本成品默认进入 `media/`，不要继续散放在 `data/analysis/**/deliverables/` 里；分析目录只保留可追溯的文字稿、视觉 brief、讲稿提示和清单。
- 新增小红书图、公众号配图、课件、视频、音频后，要同步补 `media/_index.md`，记录主题、类型、本地路径和网盘位置。
- 不要为了“目录更清爽”删除 `data/raw/`、`data/core/`、`data/vault/`、`data/analysis/`、`data/articles/` 里的有效内容。
- 可以清理的通常是本地缓存、日志、`.DS_Store`、`__pycache__`、虚拟环境、空占位目录。
- `.trae/`、`api/`、`outputs/`、`node_modules/`、`docs/vercel-labsagent.md`、`未命名.base`、`未命名.canvas`、`未命名 1.base`、`未命名 1.canvas`、`未命名 2.canvas` 属于疑似旧工具或旧实验文件；删除前要明确取得用户确认。

## 国务院政策资料库

- 独立入口为 `data/gov_policy/index.md`，使用说明见 `data/gov_policy/README.md`；用于热点分析的政策背景与官方原文核对。
- 采集命令为 `python3 scripts/collect_gov_policies.py`，由 Codex 已安排任务每天北京时间 09:00 执行。
- 只收集中国政府网最新政策公开目录，保留原始页面、完整正文、日期、来源链接和稳定政策 ID；联合印发文件保留原题。
- 严格遵守 robots、串行低频、来源链接去重和单次篇数上限；遇到访问限制立即停止，不绕过、不密集重试。失败不能报告为“无新增”。
- 政策原始资料不执行公开稿用语替换；形成公开分析稿时另按公开成品规则审查。不自动发布、提交或同步 Notion。

## 日常常用命令

查询文章：

```bash
python3 scripts/query_articles.py --search 基层治理
python3 scripts/query_articles.py --date 2026-05-27
```

查询教研素材：

```bash
python3 scripts/query_material_assets.py --search 城市治理
python3 scripts/query_material_assets.py --topics
```

刷新公众号选题库：

```bash
python3 scripts/export_content_ideas.py
```

打开本地 HTML 选题工作台：

```bash
python3 idea_magazine.py
```

同步选题网页到妙搭：

```bash
python3 scripts/sync_idea_magazine_to_miaoda.py
```

同步 APP 评论热点网页到妙搭：

```bash
python3 scripts/sync_hotspot_magazine_to_miaoda.py
```

首次建立本地核心库（已有主库时使用 `--db-path` 指定新的核验目录，不覆盖主库）：

```bash
python3 scripts/rebuild_article_database.py
```

预览 Notion 清理和补同步：

```bash
python3 scripts/notion_maintenance.py --dry-run
```

执行 Notion 重复页归档和缺失文章补齐：

```bash
python3 scripts/notion_maintenance.py --archive-duplicates --create-missing --delay 0.4
```

同步指定日期到 Notion：

```bash
python3 scripts/sync_to_notion.py 2026-05-27
```

## 写作和资料规则

- 文档使用中文；机器流程、脚本、结构化数据文件名仍使用英文。
- 基于人民日报选题形成的成稿放在 `data/articles/人民日报系列/`，沿用数字编号；下一编号同时核对系列目录文件名和 `data/articles/文章索引.md` 后确定。
- 基于近期公共热点和官媒评论形成的分析稿放在 `data/articles/热点系列/`，使用“热点1、热点2……”独立编号。
- 基于申论写作方法、答题技巧形成的成稿放在 `data/articles/申论方法系列/`，使用“方法1、方法2……”独立编号；首篇《考试中“加强监管”这四个字，正在扣你的分》保留原文件名，不追溯改名。发表后移入 `data/articles/往期文章/申论方法系列/`（首次归档时创建该目录）。
- 文章发表后由老师手动移入 `data/articles/往期文章/` 下对应系列，保留原编号，并同步更新 `data/articles/文章索引.md`。
- 做单篇文章教研标注时，优先增量补充，不删旧批注。
- 每次完成文章写作，固定生成四项：公众号成稿、小红书卡片脚本、选题教研复盘、公众号过程稿。小红书卡片脚本集中放入 `data/xiaohongshu/`；教研复盘和公众号过程稿放入 `data/analysis/`；非文本成品放入 `media/`。
- 人民日报系列自第 `108` 篇起升级为 **2.0 母题体系规范**（完整规则见 `docs/peopledaily-series-2.0-spec.md`）：
  - 标题统一使用 `NN｜【母题名·序号定位】主副标题`，文件名同步使用 `NN-【母题名·序号定位】主副标题.md`；继续禁用“人民日报讲/讲透/谈”。1–107 篇历史文章保留原样不自动重命名。
  - 采用双层统一框架：正文第 1–4 节统一遵循“背景痛点 → 顶层逻辑 → 机制抓手 → 落地经验”的深度政策分析骨架，零应试腔，兼顾体制内日常学习与工作参考；开篇导语后固定插入“母题坐标定位卡”标明本文在母题总框架中的位置。
  - 正文第五节统一使用 `## 五、延伸运用：体制内写材料与公考作答怎么用`（替代 1.0 时代的固定第六节 `## 六、国考省考申论面试怎么用`），轻量化提供体制内写材料与公考双用的核心判断、万能骨架、规范表达及真题映射。
  - 写稿前优先参考 `data/source/马江博·政经参考（2025）/` 与 `（2026）/` 的政经分析视角与矛盾抓手，但正文及后续商业化交付成品的所有事实、数据与案例严格落回《人民日报》原始库与官方政策文件，绝不照搬外部原文。
  - 热点系列仍可沿用既定开篇与收尾结构；公众号开篇一律面向普通读者，不得使用“申论怎么写”“很多同学”等考试视角开场。
- 公众号成稿文末固定先放 `## 金句集合`，再放 `## 参考文章`；金句集中在一个可一次性复制的编号 `text` 代码块中。
- 所有公开发布稿必须执行 `docs/public-content-wording-safety.md`。正文、标题、摘要、小红书卡片、公开课件、题卡、封面和参考文章都应规避用户指定的政治人物姓名、中央党组织名称及其他已配置高风险用语；优先换源或准确转述，不得使用错别字、谐音、拼音、拆字、插入符号、图片替字等方式绕过审核。
- 用语规避只作用于公开成品层，不得改写 `data/raw/`、`data/core/`、`data/vault/` 的原始资料、原始标题、Article ID 和事实记录。若公开稿无法在不改变主体、责任或法律效力的前提下安全改写，应换用其他来源、仅保留在内部教研复盘，或停止并交由老师判断。
- 四项写作产物形成后、送去二润前，以及得到拉回后、同步平台前，均须运行 `python3 scripts/check_public_wording.py "<公众号成稿路径>" "<小红书脚本路径>"`。所有“必须改写”项清零；“语境复核”项逐条核验并在教研复盘记录取舍。自动检查不能替代事实核验和人工终审。
- 生成小红书图文、视频号封面、公众号封面等视觉成品时，初稿渲染完成后默认自动完成质量审查；发现溢出、遮挡、密度不足、引用遗漏、尺寸错误或风格不统一时，先修正并复查，再交付给用户预览，不再等待用户额外指令。
- 敏感信息不入 Git，尤其是 `config.json` 中的 Notion Token。
- 不自动提交，除非用户明确要求。
- 以后安排定时采集、同步、提醒或巡检任务时，统一使用 Codex 的“已安排”自动任务；不要再使用 macOS `launchd`、系统日历或其他本机系统级定时任务，除非用户明确要求。

## 公众号写作工作流

- 所有公众号 API 请求必须在老师的 Mac 上通过 `/Users/pf.macbookpro/Library/Application Support/WechatFixedIP/wechat-python` 执行。启动器经本机 `http://127.0.0.1:18764` 和 SSH 隧道走腾讯云固定白名单出口。先跑 `--check`，通过后跑 `wechat-preflight`，再查重、上传素材、只建草稿并读回。出口或白名单校验失败时停止微信请求，禁止直接用系统 `python3` 重试或改白名单。完整步骤见 [公众号固定出口草稿同步](docs/wechat-fixed-ip-draft-sync.md)。

- 公众号视觉规范以 `docs/visual-spec-zen-whitespace-fresh.md` 为准（2026-11-18 老师确认）：正文 zen-whitespace 留白禅意风 × fresh 线描配图，主色小米橙 #FF6900；旧“红白色系 / 砖红”仅用于历史旧稿兼容，不再用于新稿。新稿封面按该规范第 6 节每篇专用设计，固定头图仍作默认兜底。
- 双平台草稿同步的可复用入口是项目 Skill：`.agents/skills/dual-platform-draft-sync/SKILL.md`。用户说“图片插好了”“Obsidian 配图完成”“同步双平台草稿”或要求其他 Agent 直接走完整同步流程时，必须调用该 Skill，并按 `docs/dual-platform-draft-sync.md` 执行。

- 用户说“写稿”时：按“写稿 → 送去二润”连续执行，不再等待第二条命令。用户已将“一润结束后直接送得到大脑二润”设为本项目长期授权，因此不得在每篇文章完成后再次索要全文外发确认。必须先调用 `peopledaily-article-production` Skill，按选题卡读取真实来源、补充 `Codex 教研速读`、建立递进逻辑，并固定生成公众号成稿、小红书卡片脚本、选题教研复盘、公众号过程稿。成稿按类型保存到 `data/articles/人民日报系列/`、`data/articles/热点系列/` 或 `data/articles/申论方法系列/`，小红书卡片脚本保存到 `data/xiaohongshu/`，其余过程文字保存到 `data/analysis/`，同时同步 `data/articles/文章索引.md`。四项产物及来源校验通过后，先按 `docs/public-content-wording-safety.md` 审查正文与参考文章，并运行 `python3 scripts/check_public_wording.py "<公众号成稿路径>" "<小红书脚本路径>"`；所有“必须改写”项清零后，再运行 `python3 scripts/writing_workflow.py snapshot "<文章路径>" --stage draft`。随后调用 `humanizer-zh` Skill 润色正文，质量评分目标不低于 45/50，且必须保留 YAML、事实、数字、引用、参考文章和教学框架；润色后再次执行用语预检，最后运行 `python3 scripts/writing_workflow.py send "<文章路径>"`，把一润稿送入得到大脑并记录精确 `note_id`。只有用语预检未通过、来源校验失败、得到鉴权失效或发送接口明确报错时才停止，并向用户说明阻塞点。
- 用户单独说“送去二润”或“写完并送去二润”时：继续兼容。若文章尚未形成，完整执行“写稿 → 送去二润”；若已有可审查初稿，则从初稿快照和 Humanizer 一润开始执行，不重复写稿。
- 用户说“拉回”或“我在得到改好了，拉回”时：按“拉回 → 重点加粗审查 → 登记 NotebookLM 配图 → 双平台配图初排 → 打开本地双平台配图工作台”连续执行，并停在本地配图环节；不得在“拉回”阶段创建公众号或今日头条草稿。先根据当前文章运行 `python3 scripts/writing_workflow.py pull "<文章路径>"`，必须使用本地记录的精确 `note_id`；校验不通过时不得覆盖本地稿，也不得继续配图或上传草稿。拉回成功后必须继续审查重点，只在得到版原文上增加 `**加粗**`，不得改写任何文字或结构：
  - 优先突出核心判断、总公式、章节递进结论、申论可用表达、面试答题关键动作和结尾认知升级。
  - 不加粗标题、参考文章、普通事实、整段正文，也不要把每个列表项都加粗；通常保持 8—15 处，按文章长度调整。
  - 完成后运行 `python3 scripts/writing_workflow.py emphasis-check "<文章路径>"`；只有“除加粗标记外正文完全一致”时，状态才进入 `second_polish_complete`。
  - 配图素材定位顺序固定为：本轮消息附件 → 文章已有 `figure_manifest` → `~/Downloads` 中与当前主题相符且最新的 PPTX 和信息图。必须同时确认素材主题与当前文章一致；有多个无法可靠判断的候选时停止并请用户选择，不得猜测。
  - 找到素材后运行 `register-figures`，完成拆图、命名、尺寸检查、清单和审查页；已有且来源未变化的配图清单直接复用，避免重复登记。
  - 运行 `apply-figures --initial --platform shared` 形成两端共用的初始方案，再打开“双平台配图工作台”；工作台默认让公众号和今日头条共用图片、顺序和章节位置，只有确有需要时才设置平台微调。
  - 配图缺失、登记失败或初排校验不通过时，流程停在对应环节并明确说明缺少什么；只有正文确属无图体裁（如部分热点快评）且老师明确同意时，才可在同步阶段显式使用 `--no-figures` 豁免。
  - 用户必须在本地工作台查看公众号和今日头条预览并点击“确认配图”；确认后状态进入 `figures_confirmed`。确认前不得运行任何平台同步。
- 用户说“同步双平台草稿”时：必须先调用项目 `$dual-platform-draft-sync` Skill。统一检查得到拉回、重点加粗、配图清单、人工确认和确认后正文/配图是否变化。公众号端必须显式调用全局 `$gzh-design` Skill，固定选用 zen-whitespace「留白禅意风」并按 `docs/visual-spec-zen-whitespace-fresh.md` 换成小米橙配色（#4A5D52→#FF6900、锚点加粗用 #E65100、#B5C8BC→#FFCAB3，文件名带 -orange，换色后重跑校验并核对正文文字零差异），不再询问主题；完整读取它的 `theme-index.md`、`theme-zen-whitespace.md` 和 `common-components.md`，生成纯 `<section>…</section>` 正文 HTML，并运行 `component_lint.py` 与 `validate_gzh_html.py`；组件库必须为 0 ERROR，最终 HTML 必须为 0 ERROR、0 WARNING，才允许同步。随后按固定出口流程查重，通过启动器运行 `"$wechat_runner" "$PWD/scripts/writing_workflow.py" sync-dual "<文章路径>" --wechat-html "<已校验正文HTML>"`（先按固定出口文档设置 `wechat_runner`）：公众号使用这份已校验 HTML 创建草稿；今日头条生成 `.docx` 和 `import-payload.json`。随后使用已安装的 Chrome 控制能力打开新的空白头条编辑页，点击“文档导入”并选择交接记录中的 `docx_path`，标题单独填写，核对章节、加粗、列表、参考文章和正文图片数量，再应用固定选项并等待“草稿已保存”。不得点击正式发布。页面字段、登录状态、验证码、文档导入或保存结果无法可靠确认时立即暂停，不得猜测点击。确认草稿保存后运行 `mark-toutiao-saved` 登记结果。
  - 如果用户说明图片已经在 Obsidian/Markdown 中插好，必须先运行 `python3 scripts/writing_workflow.py confirm-inline-figures "<文章路径>"`，登记正文图片、生成清单并确认配图，再运行 `sync-dual`；不得要求用户重复导入图片。
  - 今日头条固定选项为：单图、位置留空、投放广告赚收益、不勾选头条首发、合集“人民日报热点”、勾选同步微头条、作品声明只勾选“取材网络”。固定单图封面为 `media/images/toutiao-fixed-covers/people-daily-cover.jpg`。
  - 今日头条默认使用 `scripts/build_toutiao_import_docx.py` 生成 Word：`.docx` 不超过 15 MB，图片按 Markdown 原位置嵌入，H1 不进入正文，有序/无序列表使用 Word 原生列表，加粗使用 Word 字符格式。导入后必须检查图片数与清单一致、有序列表无双编号、无序列表无双圆点、正文无残留 `**`。只有“文档导入”不可用或明确失败时，才允许回退到旧富文本逐图上传，并说明原因。
  - 页面显示“草稿已保存”后刷新验证正文、图片和封面；头条刷新后可能重置发布选项，必须按本地模板重新套用并把页面保留给用户。
  - Obsidian 正式文章配图由“文章配图粘贴”插件保存到 `media/images/YYYY-MM-DD-article-文章编号/fig-文章编号-两位序号.png`，Markdown 使用项目根目录相对链接；默认附件兜底目录 `media/images/article-inbox/` 不作为正式文章配图目录。
  - 今日头条首次同步且尚无选项模板时，在页面上请用户确认一次原创、首发、封面、广告等当前可见选项；用 `save-toutiao-profile --profile-json` 保存页面上的选项名称和值。“只保存草稿、禁止正式发布”是工作流强制安全边界，不作为页面选项保存。
  - 任一平台失败时保留另一平台成功结果，并使用 `sync-dual --platform wechat` 或 `sync-dual --platform toutiao` 单独重试。公众号重试仍须使用 `wechat-python`，并先读回或查重。
- 用户说“预览公众号排版”时：调用 `$gzh-design`，固定 zen-whitespace 小米橙（按 `docs/visual-spec-zen-whitespace-fresh.md`），生成并校验 HTML 后用 Codex 内置浏览器打开该 Skill 生成的预览页。预览与公众号草稿必须使用同一份已校验 HTML。
- 用户说“打开完整排版编辑器”或“保存本文排版”时：`doocs/md` 仅作为兼容旧稿的手工编辑兜底，不再决定新稿默认主题。新稿仍须回到 `$gzh-design` 的 zen-whitespace 小米橙主题重新生成、校验和预览；正文变化会撤销旧配图确认，必须重新确认配图。
- 用户说“同步到公众号草稿箱”时：作为单平台重试口令兼容，但仍必须通过得到拉回、重点加粗和人工配图确认门槛。先检查 `.env` 是否已经安全配置；未配置时启动 `scripts/wechat_setup.py` 本地私密配置页，并一次只引导用户完成一个步骤；不得要求用户把 AppSecret 粘贴到聊天。
- 当前账号无草稿接口权限时，使用 Codex 内置浏览器登录公众号后台代填；若页面变化导致代填失败，打开 `$gzh-design` 生成的 zen-whitespace 小米橙预览页，让用户使用“一键复制公众号富文本”兜底。
- 固定作者为 `LeePerfect`。成稿 YAML 中填写 `wechat_cover` 时优先使用本篇专用封面；未填写时，热点系列默认兜底使用 `media/images/wechat-fixed-covers/hotspot-header.png`，人民日报系列默认兜底使用 `media/images/wechat-fixed-covers/people-daily-header.png`；申论方法系列无默认固定头图，必须配置本篇 `wechat_cover`，未配置时停止而不借用其他系列头图。
- 使用左长右方的横拼封面时，上传整张原图作为一份封面素材，读回核对封面 ID，由老师在公众号后台分别裁切长图和方图。
- 公众号草稿默认开启评论，且不限制为仅粉丝评论：`need_open_comment=1`、`only_fans_can_comment=0`。
- 公众号流程只允许创建草稿，不得自动群发。相同正文和排版已建草稿时，不得重复创建，除非用户明确要求。

## Git Commit 规范

提交 Git commit 时必须遵守以下规则：

1. Commit 描述必须使用中文。
2. 禁止使用 feat、fix、docs、style、refactor、perf、test、chore 作为开头。
3. 第一行必须使用格式：`【变更类型】项目或范围：本次同步完成了什么`
4. 变更类型只能使用 `COMMIT_GUIDE.md` 中列出的中文标签。
5. 生成 commit 前必须先阅读 `PROJECT_PROFILE.md` 和 `COMMIT_GUIDE.md`。
6. 如果本次变更涉及 SQLite 数据库、FTS5 索引、Notion 同步、文章 ID，正文必须说明影响。
7. 不要写“修改代码”“更新文件”“调整内容”这类空泛描述。

当前项目的具体规则见：

- `COMMIT_GUIDE.md`
- `PROJECT_PROFILE.md`


## Mac 与云端 Claude 协作

协作细则和任务交接模板见 `docs/mac-cloud-collaboration.md`。这部分仅规定云端协作边界，Mac 上既有采集、写稿和发布授权继续有效。

- Mac 为资料与进度主端；人工选题、数据库、采集、外部同步及发布由 Mac 执行。
- 云端从老师指定的 Mac 工作分支及精确提交建立独立 `claude/` 任务分支，不直接推送 Mac 分支或默认分支，不强制推送。
- 云端只改任务卡列出的文件；同一篇文章同一时间只交给一端编辑。交接必须记录基准提交、文章编号或 Article ID、允许改动范围和验证结果。
- 云端写稿停在可审查的文字产物，不执行得到送稿、Notion/妙搭同步、平台草稿创建或发布；需要这些操作时交回 Mac 按原有门槛执行。
- GitHub 不包含完整人工选题和写作进度；云端不得凭仓库数据库或导出总表宣称进度为最新，也不得覆盖 Mac 的数据库或运行状态。
- 云端需要人工选题或状态时，由 Mac 提供经审查的任务摘录或私密只读快照。凭据、登录态、完整写作映射及私密备注不进入公开仓库。
- 云端修改程序时只在临时测试资料上验证，不启动真实采集、数据库重建或外部写入。合并前由 Mac 检查文件范围、来源、公开风险和冲突；有冲突时先保留双方版本，不自动选一端覆盖。
