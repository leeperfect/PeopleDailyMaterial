#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
人民日报文章 A/B/C 三档自动分级引擎。

设计原则：
1. 原始全量采集保持不变；分级结果单独存入 core 库的 `article_tiers` 表，
   绝不修改 `articles` 原始字段、`article_id` 或 `data/raw/`、`data/vault/`。
2. 分级定义：
   - A 档（必读）：公考申论/面试高频治理、政策解读、评论理论、民生基层深度报道（日均约 18～24 篇）。
   - B 档（备查）：行业经济、科技文化、读者来信等专题补充材料（与 A 档一起同步 Notion）。
   - C 档（存档）：外事礼仪、国际双边、纯文艺副刊、竞技赛事简讯、企业软广、图片简讯及同日转版重复篇。
3. 支持人工覆盖（`manual_override`）：老师对单篇微调后永久生效，自动重跑不会覆盖人工标记。
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

RULE_VERSION = "v1.1"
VALID_TIERS = ("A", "B", "C")

HARD_C_TITLES_RE = re.compile(
    r"^(图片报道|图片新闻|本版责编|一版责编|欢迎赐稿|广告|公告|编者按|"
    r"八方速递|世界各地|国际简讯|国内简讯|体育简讯|文艺简讯|文化简讯|经济简讯|"
    r"《人民日报》[（\(]\d{4}年.*版[）\)])$"
)

DIPLOMATIC_PROTOCOL_RE = re.compile(
    r"(致贺电|致慰问电|致贺信|互致贺电|"
    r"复信.*(?:友人|青年|学生|学者|代表|人士|青少年|儿童)|"
    r"回信.*(?:外国|国际|美国|英国|法国|俄罗斯|非洲|拉美|阿拉伯|太平洋|友人|留学生)|"
    r"同.*(?:总统|总理|首相|国王|苏丹|元首|外长|外交大臣|国务卿|议长|参议长|众议长|秘书长).*(?:会谈|会见|通电话|互致贺电|举行会谈|茶叙|交谈)|"
    r"(?:会见|会谈|集体会见).*(?:总统|总理|首相|国王|外长|外交大臣|国务卿|议长|代表团|考察团|访华|来华|客人|外宾|使节|大使|国际组织)|"
    r"率团(?:访问|出席|赴)|结束出访回到|乘专机(?:离开|抵达)|离京(?:赴|出席|对.*进行)|"
    r"递交国书|任免驻外大使|向.*(?:敬献花圈|致唁电)|"
    r"(?:出席|举行).*(?:欢迎宴会|双边会见|外交部长会议|外长会)|"
    r"(?:外文版|语版).*(?:播出|出版|发行|首发)|"
    r"在(?:越南|老挝|柬埔寨|俄罗斯|美国|法国|德国|英国|巴西|秘鲁|智利|哈萨克斯坦|乌兹别克斯坦|南非|埃及|沙特|肯尼亚|尼日利亚).*举行)"
)

FOREIGN_COLUMN_RE = re.compile(
    r"[（\(](?:和音|寰宇平|国际论坛|大使随笔|国际视点|环球走笔|钟声|国纪平|国际观察|世界周刊|"
    r"域外传真|驻外记者来信|国际科技前沿|科技大观|创新汇|国际札记|环球掠影|国际副刊|"
    r"202\d中非[^）\)]*|APEC[^）\)]*|瞩望[^）\)]*APEC[^）\)]*)(?:·[^）\)]*)?[）\)]"
)

SECTION03_FOREIGN_TOPIC_RE = re.compile(
    r"(联合国|全球治理|人类命运共同体|多边主义|文明互鉴|全球南方|中非|中欧|中美|中俄|中拉|中阿|"
    r"中亚|东盟|上合组织|金砖国家|亚太共同体|外国人士|国际社会|多国人士|海外人士|各国人士|驻华使节|外媒)"
)

PERSONNEL_DISCIPLINE_BRIEF_RE = re.compile(
    r"(涉嫌严重违纪违法.*接受.*审查调查|严重违纪违法被开除党籍|依法提起公诉|一审宣判|"
    r"当选中共.*省委书记|任中共.*省委.*书记|任.*代省长|任.*代理省长|同志逝世|遗体在.*火化)"
)

SPORTS_COMPETITION_RE = re.compile(
    r"(夺冠|夺金|摘金|银牌|铜牌|奖牌|晋级|决赛|半决赛|小组赛|世锦赛|世界杯|奥运会|冬奥会|"
    r"亚运会|全运会|大满贯|公开赛|大奖赛|联赛|巡回赛|战胜|击败|不敌|完胜|惜败)"
)

MASS_SPORTS_KEEP_RE = re.compile(
    r"(群众体育|全民健身|户外运动|冰雪经济|冰雪运动|体育消费|村超|村BA|村舞|校园体育|青少年体育)"
)

HIGH_VALUE_COLUMNS_RE = re.compile(
    r"[（\(](?:人民时评|人民论坛|评论员观察|现场评论|今日谈|人民锐评|金台锐评|金台随笔|暖闻热评|"
    r"思想纵横|专题深思|有的放矢|纵横|民生观|民生一线|经济时评|经济聚焦|大数据观察|财米油盐|财经观|财经深一度|深度观察|"
    r"政策解读|政策问答|权威访谈|权威发布|读者点题|金台视线|百姓关注|来论|快评|微观|新语|有所思|专家点评|连线评论员|"
    r"法治头条|法治聚焦|以案说法|探访|一线行走|活力中国调研行|记者调查|高质量发展故事汇|"
    r"习近平经济思想实践调查报告|经济新方位|学习贯彻党的二十届|贯彻.*全会精神|"
    r"总书记的人民情怀|总书记的关切|“十五五”|开局起步“十五五”)(?:[^）\)]*)[）\)]"
)

SECONDARY_GOOD_COLUMNS_RE = re.compile(
    r"[（\(](?:编辑手记|快人快语|艺文观察|锐见|文艺评论|坚持“两创”|治理之道|基层治理|调查与思考|监督哨|"
    r"信息服务台|服务窗|身边事|反馈|建议|微观察|民生微镜头|文化只眼|大督查|人民眼|延伸阅读|新知|守望|"
    r"美丽中国|党旗在基层一线高高飘扬|新春走基层|来信调查|群众体育赛事观察)(?:[^）\)]*)[）\)]"
)

SHENLUN_CORE_TOPICS_RE = re.compile(
    r"(基层治理|社区治理|小区治理|乡村全面振兴|乡村振兴|城乡融合|和美乡村|千万工程|公共服务|基本公共服务|民生|"
    r"养老|银发经济|适老化|托育|生育支持|就业|新就业群体|灵活就业|农民工|欠薪|三支一扶|社保|医保|医疗|紧密型县域医共体|"
    r"县域经济|新型城镇化|城市更新|人民城市|老旧小区|物业|完整社区|便民|"
    r"新质生产力|人工智能|具身智能|大模型|算法|算力|数字经济|数字治理|数字政府|政务服务|高效办成一件事|"
    r"营商环境|全国统一大市场|反内卷|民营经济|民营企业|专精特新|清欠|账款|"
    r"首发经济|冰雪经济|低空经济|夜间经济|县域商业|服务消费|扩大内需|以旧换新|"
    r"科技创新|科技成果转化|产学研|科技金融|基础研究|未来产业|产业链|先进制造业|传统产业|人才|"
    r"生态文明|绿色发展|绿色转型|碳达峰|碳中和|污染防治|流域治理|生态保护|生态补偿|林长制|河湖长制|循环利用|"
    r"文化传承|中华优秀传统文化|非遗|文旅融合|文物保护|文化遗产|工业遗产|工业旅游|博物馆|全民阅读|公共文化|文化产业|"
    r"知识产权|法治政府|严格规范公正文明执法|行政执法|涉企执法|未成年人保护|消费者权益|个人信息|隐私|网络暴力|电信网络诈骗|"
    r"应急管理|安全生产|防灾减灾|韧性城市|基层应急|食品安全|药品安全|粮食安全|耕地保护|高标准农田|种业|"
    r"形式主义|为基层减负|指尖上的形式主义|督检考|正确政绩观|政绩观|作风建设|干部担当|容错纠错|群众路线|信访|矛盾纠纷|枫桥经验|12345)"
)

CORPORATE_SOFT_AD_RE = re.compile(
    r"(?:"
    r"^[\u4e00-\u9fa5A-Za-z0-9（）\(\)·]{2,20}"
    r"(?:银行|分行|支行|农商行|信用社|国家电网|南方电网|国网[\u4e00-\u9fa5]+公司|供电局|供电公司|城西公司|"
    r"集团|股份有限公司|有限公司|有限责任公司|人寿|中国移动|中国联通|中国电信|酒业|药业|茅台|五粮液|"
    r"职业技术学院|理工大学|师范大学|中医药大学|医科大学)(?:\s+|：|:)"
    r"|"
    r"\s{2,}(?:国家电网|南方电网|国网[\u4e00-\u9fa5]+|[\u4e00-\u9fa5]{2,12}"
    r"(?:银行|分行|支行|供电局|供电公司|有限责任公司|股份有限公司|职业技术学院))"
    r")"
)

HIGH_SECTIONS = {"评论", "理论"}
CORE_SECTIONS = {
    "政治", "社会", "经济", "生态", "文化", "党建", "法治",
    "民生", "教育", "民主政治", "新农村", "记者调查", "消费", "绿色", "健康",
}
MID_SECTIONS = {
    "财经", "产经", "文化遗产", "科技", "科技·新知", "人文", "新青年",
    "读者来信", "视觉", "特别报道", "专题", "各地传真", "两会特刊", "假日生活", "文件",
}
LOW_SECTIONS = {"国际", "副刊", "国际副刊", "港澳台侨", "国防", "体育", "综合"}


def init_tier_schema(conn: sqlite3.Connection) -> None:
    """在核心库中创建独立分级表（幂等，不改动原有表结构）。"""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS article_tiers (
            article_id TEXT PRIMARY KEY,
            date TEXT NOT NULL,
            tier TEXT NOT NULL CHECK(tier IN ('A', 'B', 'C')),
            score INTEGER NOT NULL,
            reason TEXT NOT NULL,
            reasons_json TEXT NOT NULL,
            rule_version TEXT NOT NULL,
            manual_override TEXT CHECK(manual_override IN ('A', 'B', 'C') OR manual_override IS NULL),
            override_note TEXT,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(article_id) REFERENCES articles(article_id) ON DELETE CASCADE
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_article_tiers_date_tier ON article_tiers(date, tier)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_article_tiers_override ON article_tiers(manual_override)")


def evaluate_article(article: Dict, *, is_duplicate_continuation: bool = False) -> Dict:
    """对单篇文章执行规则打分，返回包含 tier / score / reason / reasons 的字典。"""
    title = (article.get("title") or "").strip()
    raw_sec = article.get("section_name") or article.get("plate") or ""
    sec = re.sub(r"\s+", "", raw_sec)
    raw_sno = str(article.get("section_no") or "").replace("第", "").replace("版", "").strip()
    sno = raw_sno.zfill(2) if raw_sno.isdigit() else raw_sno
    author = (article.get("author") or "").strip()
    content = article.get("content") or article.get("markdown_body") or ""
    wc = int(article.get("word_count") or len(content))
    lead = content[:700]

    reasons: List[str] = []

    if is_duplicate_continuation:
        reasons.append("同日转版重复篇章（前版已收录）")
        return _pack_result("C", 5, reasons, is_duplicate_continuation=True)

    if HARD_C_TITLES_RE.match(title) or wc < 60:
        reasons.append("图片报道或版面简讯等非正文素材")
        return _pack_result("C", 0, reasons)

    if sec in ("广告", "公告"):
        reasons.append("广告或公告专版")
        return _pack_result("C", 5, reasons)

    m_hv = HIGH_VALUE_COLUMNS_RE.search(title)
    m_sec_col = SECONDARY_GOOD_COLUMNS_RE.search(title)
    is_commentator = ("本报评论员" in author) or ("社论" in title) or ("评论员" in title)

    if not author and not m_hv and not m_sec_col and CORPORATE_SOFT_AD_RE.search(title):
        reasons.append("机构或企业宣传专稿（无记者署名）")
        return _pack_result("C", 15, reasons)

    if DIPLOMATIC_PROTOCOL_RE.search(title):
        reasons.append("外事礼仪或国际双边动态")
        return _pack_result("C", 10, reasons)

    if PERSONNEL_DISCIPLINE_BRIEF_RE.search(title) and wc < 600:
        reasons.append("人事任免或执纪审查简讯")
        return _pack_result("C", 15, reasons)

    score = 52
    is_sec03_foreign = False

    if sec in HIGH_SECTIONS:
        score += 24
        reasons.append(f"{sec}版重点文章")
    elif sec in CORE_SECTIONS:
        score += 14
        reasons.append(f"{sec}版治理与民生报道")
    elif "要闻" in sec:
        if sno == "03" and (
            FOREIGN_COLUMN_RE.search(title)
            or SECTION03_FOREIGN_TOPIC_RE.search(title + " " + lead[:250])
        ):
            is_sec03_foreign = True
            score -= 24
            reasons.append("要闻三版国际外事报道")
        else:
            score += 10
            if sno == "01" and wc >= 2500:
                score += 8
                reasons.append("头版重磅长文")
            else:
                reasons.append("要闻版国内报道")
    elif sec in MID_SECTIONS:
        score += 6
        reasons.append(f"{sec}版专题报道")
    elif sec in LOW_SECTIONS:
        score -= 18
        reasons.append(f"{sec}版非核心版面")
    else:
        if sno in ("01", "02", "04", "05", "06", "07", "09"):
            score += 10
            reasons.append("重点版面文章")
        else:
            score += 4
            reasons.append("常规版面文章")

    if FOREIGN_COLUMN_RE.search(title):
        score -= 22
        reasons.append("国际外事栏目")
    elif "·" in author and sec in ("要闻", "国际", "理论"):
        score -= 16
        reasons.append("外方署名国际文章")

    if sec == "体育":
        if MASS_SPORTS_KEEP_RE.search(title):
            score += 14
            reasons.append("群众体育与全民健身题材")
        elif SPORTS_COMPETITION_RE.search(title + " " + lead[:150]):
            score -= 20
            reasons.append("竞技体育赛事动态")

    if m_hv:
        score += 24
        reasons.append(f"核心栏目{m_hv.group(0)}")
    elif is_commentator:
        score += 24
        reasons.append("本报评论员/社论")
    elif m_sec_col:
        score += 16
        reasons.append(f"特色栏目{m_sec_col.group(0)}")

    t_match = SHENLUN_CORE_TOPICS_RE.search(title)
    c_match = SHENLUN_CORE_TOPICS_RE.search(lead)
    if t_match:
        score += 16
        reasons.append(f"标题聚焦「{t_match.group(0)}」")
    elif c_match and not is_sec03_foreign and sec not in ("国际", "国际副刊", "港澳台侨", "国防"):
        score += 8
        reasons.append(f"内容涉及「{c_match.group(0)}」")

    # 综合版的深度文化、工业遗产类专题（老师 2026-12-01 实际提档反馈）：从 C 提到 B 备查。
    if sec == "综合" and (t_match or c_match) and wc >= 1200:
        score += 24
        reasons.append("综合版深度专题")

    has_strong_col = bool(m_hv or m_sec_col or is_commentator or sec == "评论")
    if wc < 160 and not has_strong_col:
        score -= 26
        reasons.append(f"超短简讯（{wc}字）")
    elif wc < 280 and not (has_strong_col or t_match):
        score -= 15
        reasons.append(f"简讯篇幅（{wc}字）")
    elif wc < 420 and not (has_strong_col or t_match):
        score -= 6
        reasons.append(f"短消息（{wc}字）")
    elif wc >= 1200:
        score += 8
        reasons.append(f"深度篇幅（{wc}字）")
    elif wc >= 750:
        score += 4

    if sec in ("副刊", "国际副刊"):
        if not (m_hv or m_sec_col or t_match):
            score = min(score, 42)
    if sec in ("国际", "港澳台侨", "国防"):
        if not (t_match and not FOREIGN_COLUMN_RE.search(title)):
            score = min(score, 44)

    if score >= 78:
        tier = "A"
    elif score >= 52:
        tier = "B"
    else:
        tier = "C"

    return _pack_result(tier, score, reasons)


def _pack_result(
    tier: str,
    score: int,
    reasons: List[str],
    *,
    is_duplicate_continuation: bool = False,
) -> Dict:
    summary = "；".join(reasons[:3]) if reasons else "常规分级"
    return {
        "tier": tier,
        "score": score,
        "reason": summary,
        "reasons": reasons,
        "rule_version": RULE_VERSION,
        "is_duplicate_continuation": is_duplicate_continuation,
    }


def evaluate_articles_batch(articles: Sequence[Dict]) -> List[Tuple[Dict, Dict]]:
    """按日期+版面顺序批量评估，自动识别同日同文转版重复篇。"""
    def sort_key(item: Dict) -> Tuple[str, str, str]:
        sno = str(item.get("section_no") or "").replace("第", "").replace("版", "").strip()
        sno_norm = sno.zfill(2) if sno.isdigit() else (sno or "99")
        return (item.get("date") or "", sno_norm, item.get("article_id") or "")

    ordered = sorted(articles, key=sort_key)
    seen_day_sig = set()
    evaluated: List[Tuple[Dict, Dict]] = []

    for article in ordered:
        content = article.get("content") or article.get("markdown_body") or ""
        wc = int(article.get("word_count") or len(content))
        chash = article.get("content_hash") or (str(hash(content)) if content else "")
        sig = (article.get("date") or "", (article.get("title") or "").strip(), chash)
        is_dup = False
        if chash and wc >= 200:
            if sig in seen_day_sig:
                is_dup = True
            else:
                seen_day_sig.add(sig)
        result = evaluate_article(article, is_duplicate_continuation=is_dup)
        evaluated.append((article, result))

    return evaluated


def upsert_article_tiers(
    conn: sqlite3.Connection,
    articles: Sequence[Dict],
) -> Dict[str, int]:
    """计算并写入 `article_tiers`，保留已有 `manual_override` 不被覆盖。"""
    init_tier_schema(conn)
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    evaluated = evaluate_articles_batch(articles)
    counts = {"A": 0, "B": 0, "C": 0}

    with conn:
        for article, res in evaluated:
            aid = article["article_id"]
            dt = article.get("date") or ""
            conn.execute(
                """
                INSERT INTO article_tiers (
                    article_id, date, tier, score, reason, reasons_json, rule_version, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(article_id) DO UPDATE SET
                    date=excluded.date,
                    tier=excluded.tier,
                    score=excluded.score,
                    reason=excluded.reason,
                    reasons_json=excluded.reasons_json,
                    rule_version=excluded.rule_version,
                    updated_at=excluded.updated_at
                """,
                (
                    aid,
                    dt,
                    res["tier"],
                    res["score"],
                    res["reason"],
                    json.dumps(res["reasons"], ensure_ascii=False),
                    res["rule_version"],
                    now,
                ),
            )
            row = conn.execute(
                "SELECT COALESCE(manual_override, tier) FROM article_tiers WHERE article_id = ?",
                (aid,),
            ).fetchone()
            eff = row[0] if row else res["tier"]
            counts[eff] = counts.get(eff, 0) + 1

    return counts


def set_manual_tier_override(
    conn: sqlite3.Connection,
    article_id: str,
    override_tier: Optional[str],
    note: str = "",
) -> bool:
    """设置或清除人工分级微调（override_tier 传 None 表示恢复自动分级）。"""
    if override_tier is not None and override_tier not in VALID_TIERS:
        raise ValueError(f"无效档位：{override_tier}，仅支持 A / B / C")

    init_tier_schema(conn)
    article_row = conn.execute("SELECT * FROM articles WHERE article_id = ?", (article_id,)).fetchone()
    if not article_row:
        return False

    existing = conn.execute("SELECT article_id FROM article_tiers WHERE article_id = ?", (article_id,)).fetchone()
    if not existing:
        upsert_article_tiers(conn, [dict(article_row)])

    now = datetime.now().astimezone().isoformat(timespec="seconds")
    with conn:
        conn.execute(
            """
            UPDATE article_tiers
            SET manual_override = ?, override_note = ?, updated_at = ?
            WHERE article_id = ?
            """,
            (override_tier, note.strip() or None, now, article_id),
        )
    return True


NOTION_TIERS = ("A", "B")


def effective_tier(conn: sqlite3.Connection, article_id: str) -> Optional[str]:
    row = conn.execute(
        "SELECT COALESCE(manual_override, tier) FROM article_tiers WHERE article_id = ?",
        (article_id,),
    ).fetchone()
    return row[0] if row else None


def apply_tier_override(
    conn: sqlite3.Connection,
    article_id: str,
    override_tier: Optional[str],
    note: str = "",
) -> Optional[Dict]:
    """人工调档并维护同步状态：跨越“进 Notion（A/B）/不进（C）”边界时，撤销当日绿点。

    返回 {'date', 'old_tier', 'new_tier', 'notion_reset'}；文章不存在返回 None。
    """
    from modules.date_selector import unmark_date_synced

    old = effective_tier(conn, article_id)
    if not set_manual_tier_override(conn, article_id, override_tier, note=note):
        return None
    new = effective_tier(conn, article_id)
    row = conn.execute("SELECT date FROM articles WHERE article_id = ?", (article_id,)).fetchone()
    day = row[0] if row else ""
    crossed = (old in NOTION_TIERS) != (new in NOTION_TIERS)
    reset = bool(day and crossed and unmark_date_synced(day))
    return {"date": day, "old_tier": old, "new_tier": new, "notion_reset": reset}


def parse_tiers_arg(raw: Optional[str]) -> Optional[Tuple[str, ...]]:
    """解析命令行档位参数，如 'A,B' 或 'A' -> ('A', 'B')。"""
    if raw is None:
        return None
    parts = [p.strip().upper() for p in re.split(r"[,，\s]+", raw) if p.strip()]
    if not parts:
        return None
    invalid = [p for p in parts if p not in VALID_TIERS]
    if invalid:
        raise ValueError(f"无效分级档位：{', '.join(invalid)}（仅支持 A、B、C）")
    return tuple(dict.fromkeys(parts))
