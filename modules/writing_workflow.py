#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""公众号写作工作流的共享规则与本地状态管理。"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PUBLIC_CONFIG_PATH = PROJECT_ROOT / "writing_workflow.json"


def load_public_config() -> dict[str, Any]:
    with PUBLIC_CONFIG_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def project_path(value: str | os.PathLike[str]) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, path)


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def split_frontmatter(markdown_text: str) -> tuple[str, str, dict[str, Any]]:
    """返回带分隔符的 YAML、正文和解析后的 YAML。"""
    match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n)?", markdown_text, re.S)
    if not match:
        return "", markdown_text, {}
    raw_yaml = match.group(1)
    parsed = yaml.safe_load(raw_yaml) or {}
    if not isinstance(parsed, dict):
        parsed = {}
    frontmatter = f"---\n{raw_yaml}\n---"
    return frontmatter, markdown_text[match.end():].lstrip("\r\n"), parsed


def join_frontmatter(frontmatter: str, body: str) -> str:
    prefix = f"{frontmatter}\n\n" if frontmatter else ""
    return prefix + body.rstrip() + "\n"


def body_hash(body: str) -> str:
    normalized = body.replace("\r\n", "\n").strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def article_key(article_path: Path) -> str:
    relative = article_path.resolve().relative_to(PROJECT_ROOT)
    return str(relative)


def workflow_id(article_path: Path) -> str:
    return hashlib.sha256(article_key(article_path).encode("utf-8")).hexdigest()[:12]


def state_path(config: dict[str, Any] | None = None) -> Path:
    config = config or load_public_config()
    return project_path(config["workflow_state"])


def load_state(config: dict[str, Any] | None = None) -> dict[str, Any]:
    path = state_path(config)
    if not path.exists():
        return {"schema_version": 1, "articles": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise ValueError(f"写作记录无法读取，已停止，原文件未覆盖：{path}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("articles"), dict):
        raise ValueError(f"写作记录格式不正确，已停止：{path}")
    data.setdefault("schema_version", 1)
    return data


def save_state(state: dict[str, Any], config: dict[str, Any] | None = None) -> None:
    atomic_write_json(state_path(config), state)


def article_state(
    state: dict[str, Any],
    article_path: Path,
    *,
    create: bool = False,
) -> dict[str, Any] | None:
    key = article_key(article_path)
    if create:
        return state.setdefault("articles", {}).setdefault(
            key,
            {
                "workflow_id": workflow_id(article_path),
                "article_path": key,
                "created_at": datetime.now().isoformat(timespec="seconds"),
            },
        )
    return state.get("articles", {}).get(key)


def detect_series(article_path: Path, metadata: dict[str, Any]) -> str:
    series_by_dir = {"申论方法系列": "shenlun_method", "热点系列": "hotspot", "人民日报系列": "people_daily"}
    for folder in reversed(article_path.parent.parts):
        if folder in series_by_dir:
            return series_by_dir[folder]
    candidates = " ".join(str(metadata.get(key, "")) for key in ("series", "series_no", "topic", "title"))
    series_no = str(metadata.get("series_no") or "")
    if "申论方法系列" in candidates or series_no.startswith("方法"):
        return "shenlun_method"
    if "热点系列" in candidates or series_no.startswith("热点"):
        return "hotspot"
    if "人民日报" in candidates:
        return "people_daily"
    raise ValueError("无法确定文章系列，请放入人民日报、热点或申论方法的对应系列目录")


def cover_for_article(
    article_path: Path,
    metadata: dict[str, Any],
    config: dict[str, Any],
) -> Path:
    series = detect_series(article_path, metadata)
    value = metadata.get("wechat_cover") or config.get("covers", {}).get(series)
    if not value:
        raise ValueError("没有为该系列配置公众号封面，请在文章 YAML 的 wechat_cover 填写本篇封面的项目相对路径")
    cover = project_path(value).resolve()
    if not cover.is_relative_to(PROJECT_ROOT.resolve()) or cover.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
        raise ValueError("公众号封面必须是项目内的 PNG 或 JPEG 图片")
    if not cover.is_file():
        raise FileNotFoundError(f"公众号封面不存在：{cover}")
    return cover


def effective_layout(
    metadata: dict[str, Any],
    config: dict[str, Any] | None = None,
    article_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    config = config or load_public_config()
    layout = dict(config["doocs"]["default_layout"])
    override = metadata.get("wechat_layout") or {}
    if isinstance(override, dict):
        for key, value in override.items():
            if key in layout:
                layout[key] = value
    if isinstance(article_override, dict):
        for key, value in article_override.items():
            if key in layout:
                layout[key] = value
    return layout


def title_from_article(article_path: Path, metadata: dict[str, Any], body: str) -> str:
    for key in ("wechat_title", "title"):
        value = metadata.get(key)
        if value:
            return str(value).strip()
    match = re.search(r"^#\s+(.+)$", body, re.M)
    if match:
        return match.group(1).strip()
    name = article_path.stem.replace("【R】", "")
    return re.sub(r"^(?:热点|方法|[\u4e00-\u9fff]+冲刺)?\d+-", "", name).strip()


def digest_from_article(metadata: dict[str, Any], body: str, limit: int = 120) -> str:
    if metadata.get("digest"):
        return str(metadata["digest"]).strip()[:limit]
    cleaned = re.sub(r"```.*?```", "", body, flags=re.S)
    for block in re.split(r"\n\s*\n", cleaned):
        text = block.strip()
        if not text or text.startswith(("#", "-", "*", ">", "|", "---")):
            continue
        text = re.sub(r"!\[[^\]]*]\([^)]*\)", "", text)
        text = re.sub(r"\[([^\]]+)]\([^)]*\)", r"\1", text)
        text = re.sub(r"[*_`#>]", "", text).strip()
        if text:
            return text[:limit]
    return ""


def snapshot_directory(article_path: Path, metadata: dict[str, Any]) -> Path:
    article_date = str(metadata.get("date") or date.today().isoformat())
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", article_date):
        article_date = date.today().isoformat()
    return (
        PROJECT_ROOT
        / "data"
        / "analysis"
        / article_date
        / "writing-workflow"
        / workflow_id(article_path)
    )


def save_snapshot(
    article_path: Path,
    metadata: dict[str, Any],
    filename: str,
    content: str,
) -> Path:
    path = snapshot_directory(article_path, metadata) / filename
    atomic_write_text(path, content)
    return path


def structural_issues(old_body: str, new_body: str) -> list[str]:
    issues: list[str] = []
    old_length = len(old_body.strip())
    new_length = len(new_body.strip())
    if old_length and new_length < old_length * 0.65:
        issues.append(
            f"二润稿仅为原正文的 {new_length / old_length:.0%}，疑似大段内容丢失"
        )
    if re.search(r"^#\s+", old_body, re.M) and not re.search(r"^#\s+", new_body, re.M):
        issues.append("二润稿丢失一级标题")
    reference_pattern = r"^##\s*(?:参考文章|参考资料|资料来源)"
    if re.search(reference_pattern, old_body, re.M) and not re.search(reference_pattern, new_body, re.M):
        issues.append("二润稿丢失参考文章/资料来源栏目")
    old_urls = set(re.findall(r"https?://[^\s)>]+", old_body))
    new_urls = set(re.findall(r"https?://[^\s)>]+", new_body))
    missing_urls = sorted(old_urls - new_urls)
    if missing_urls:
        issues.append(f"二润稿丢失 {len(missing_urls)} 个来源链接")
    return issues


def unified_diff(old_body: str, new_body: str) -> str:
    lines = difflib.unified_diff(
        old_body.splitlines(),
        new_body.splitlines(),
        fromfile="before-getnote",
        tofile="after-getnote",
        lineterm="",
    )
    return "\n".join(lines) + "\n"


def without_bold_markup(markdown: str) -> str:
    """移除 Markdown 加粗标记，用于确认重点审查没有改动文字。"""
    return markdown.replace("**", "")


def bold_phrases(markdown: str) -> list[str]:
    """提取单段内的 Markdown 加粗内容。"""
    return [
        match.strip()
        for match in re.findall(r"\*\*([^\n]+?)\*\*", markdown)
        if match.strip()
    ]


def emphasis_only_issues(before_body: str, after_body: str) -> list[str]:
    issues: list[str] = []
    if without_bold_markup(before_body) != without_bold_markup(after_body):
        issues.append("重点审查除加粗标记外还改变了正文文字或结构")
    before_phrases = set(bold_phrases(before_body))
    after_phrases = set(bold_phrases(after_body))
    if not (after_phrases - before_phrases):
        issues.append("重点审查没有新增任何加粗内容")
    return issues


def load_dotenv_values() -> dict[str, str]:
    """读取项目 .env；不会输出任何值。"""
    path = PROJECT_ROOT / ".env"
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def file_sha256(path: Path) -> str:
    """计算文件的 SHA256 哈希值。"""
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ExternalDraftMode:
    """外部成稿登记模式的语义常量。

    区分两种不同场景，避免混淆：
    - POLISH_COMPLETED_EXTERNALLY: 用户在得到大脑以外的渠道完成了二润（如手动编辑、
      其他润色工具、直接定稿），现在提交最终成稿；语义上等同于"已完成二润"。
    - POLISH_NOT_APPLICABLE: 本稿性质决定不需要外部二润（如纯技术文档、已定稿公文），
      用户明确豁免；语义上是"二润不适用"。

    两者都不伪造得到大脑 pull 记录，但状态含义不同。
    """

    POLISH_COMPLETED_EXTERNALLY = "polish_completed_externally"
    POLISH_NOT_APPLICABLE = "polish_not_applicable"

    VALID_MODES = (POLISH_COMPLETED_EXTERNALLY, POLISH_NOT_APPLICABLE)

    @classmethod
    def label(cls, mode: str) -> str:
        labels = {
            cls.POLISH_COMPLETED_EXTERNALLY: "外部二润已完成",
            cls.POLISH_NOT_APPLICABLE: "二润不适用",
        }
        return labels.get(mode, mode)


def validate_external_draft_registration(
    article_path: Path,
    *,
    expected_hash: str,
    authorization_reason: str,
    target_platform: str,
    mode: str = ExternalDraftMode.POLISH_COMPLETED_EXTERNALLY,
) -> dict[str, Any]:
    """校验外部成稿登记请求的合法性。

    这是"免二润"入口的核心校验：用户提供现成稿、明确授权跳过得到大脑往返。
    必须记录源 hash、授权证据、单篇单平台范围、时间；不能让其他稿默认绕二润。

    Args:
        article_path: 文章路径
        expected_hash: 用户提供的源稿 SHA256 哈希值
        authorization_reason: 用户明确的授权理由
        target_platform: 目标平台（wechat, toutiao, wechat_only）
        mode: 外部成稿模式，区分"外部二润已完成"和"二润不适用"

    Returns:
        包含校验结果和计算值的字典，校验失败时 issues 非空。
    """
    issues: list[str] = []

    if not article_path.exists():
        issues.append(f"文章不存在：{article_path}")
        return {"ok": False, "issues": issues}

    if mode not in ExternalDraftMode.VALID_MODES:
        issues.append(
            f"外部成稿模式不正确：{mode}（允许值："
            f"{', '.join(ExternalDraftMode.VALID_MODES)}）"
        )

    if not expected_hash or len(expected_hash) != 64:
        issues.append("源稿 SHA256 哈希值格式不正确（应为64位十六进制）")

    if not authorization_reason or len(authorization_reason) < 10:
        issues.append("授权理由过短，必须明确说明为什么本篇可跳过得到大脑二润")

    if target_platform not in ("wechat", "toutiao", "wechat_only"):
        issues.append(f"目标平台不正确：{target_platform}（允许值：wechat, toutiao, wechat_only）")

    actual_hash = file_sha256(article_path)
    if expected_hash and actual_hash != expected_hash:
        issues.append(
            f"源稿 SHA256 不匹配：\n"
            f"  预期：{expected_hash}\n"
            f"  实际：{actual_hash}\n"
            f"请确认文章未被修改，或更新预期哈希值"
        )

    source = article_path.read_text(encoding="utf-8")
    _, body, _ = split_frontmatter(source)
    if not body.strip():
        issues.append("文章正文为空")

    return {
        "ok": not issues,
        "issues": issues,
        "actual_hash": actual_hash,
        "body_hash": body_hash(body),
        "mode": mode,
        "mode_label": ExternalDraftMode.label(mode),
    }


def validate_external_candidate_import(
    article_path: Path,
    candidate_path: Path,
    *,
    source_evidence: str,
) -> dict[str, Any]:
    """校验外部二润候选稿导入请求的合法性。

    这是"外部二润已完成"的候选导入入口：用户在得到官方网页等渠道完成润色，
    手动取回候选稿，现在需要安全导入并覆盖本地文章。

    与标准 pull 的区别：
    - 不调用 getnote CLI
    - 记录真实候选来源证据
    - 执行相同的结构校验

    Args:
        article_path: 原始文章路径
        candidate_path: 外部候选稿路径
        source_evidence: 候选稿来源证据（如"得到官方网页@润色一下 2026-11-22"）

    Returns:
        包含校验结果的字典，校验失败时 issues 非空。
    """
    issues: list[str] = []

    if not article_path.exists():
        issues.append(f"原始文章不存在：{article_path}")
        return {"ok": False, "issues": issues}

    if not candidate_path.exists():
        issues.append(f"候选稿不存在：{candidate_path}")
        return {"ok": False, "issues": issues}

    if not source_evidence or len(source_evidence) < 10:
        issues.append('来源证据过短，必须说明候选稿从哪里取回（如"得到官方网页@润色一下"）')

    original_source = article_path.read_text(encoding="utf-8")
    _, original_body, original_metadata = split_frontmatter(original_source)
    if not original_body.strip():
        issues.append("原始文章正文为空")

    candidate_source = candidate_path.read_text(encoding="utf-8")
    _, candidate_body, _ = split_frontmatter(candidate_source)
    if not candidate_body.strip():
        issues.append("候选稿正文为空")

    if issues:
        return {"ok": False, "issues": issues}

    original_hash = body_hash(original_body)
    candidate_hash = body_hash(candidate_body)

    if original_hash == candidate_hash:
        issues.append("候选稿正文与原始文章完全一致，无需导入")

    # 执行与标准 pull 相同的结构校验
    structure_issues = structural_issues(original_body, candidate_body)
    if structure_issues:
        issues.extend(structure_issues)

    return {
        "ok": not issues,
        "issues": issues,
        "original_hash": original_hash,
        "candidate_hash": candidate_hash,
        "original_file_hash": file_sha256(article_path),
        "candidate_file_hash": file_sha256(candidate_path),
        "original_metadata": original_metadata,
        "structure_issues": structure_issues,
    }
