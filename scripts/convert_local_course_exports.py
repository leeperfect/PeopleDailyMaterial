#!/usr/bin/env python3
"""将已导出的本地文稿逐份转换为 Markdown。"""

import argparse
import io
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote


INDEX_NAME = "index.md"
NATIVE_FORMATS = {".md", ".txt"}
CONVERTED_FORMATS = {".docx", ".html", ".htm"}


def file_key(path: Path) -> str:
    return unicodedata.normalize("NFC", path.as_posix()).casefold()


def write_index(output: Path, completed: list[Path], failed: list[tuple[Path, str]]) -> None:
    lines = [
        "# 文稿索引",
        "",
        f"成功 {len(completed)} 份，失败 {len(failed)} 份。",
        "",
    ]
    for path in completed:
        label = path.with_suffix("").as_posix().replace("[", "［").replace("]", "］")
        lines.append(f"- [{label}]({quote(path.as_posix())})")

    if failed:
        lines.extend(["", "## 转换失败", ""])
        lines.extend(f"- {path.as_posix()} · {reason}" for path, reason in failed)

    (output / INDEX_NAME).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="已导出文稿所在文件夹")
    parser.add_argument("output", type=Path, help="新的 Markdown 输出文件夹")
    args = parser.parse_args()
    source = args.source.expanduser().resolve()
    output = args.output.expanduser().resolve()
    if not source.is_dir():
        parser.error(f"找不到文稿文件夹 {source}")
    if output.exists() or source in output.parents:
        parser.error("请选择原文稿目录之外、尚未创建的输出文件夹。")

    documents = sorted(
        path for path in source.rglob("*")
        if not path.is_symlink() and path.is_file()
        and path.suffix.lower() in NATIVE_FORMATS | CONVERTED_FORMATS
        and not any(part.startswith((".", "~$")) for part in path.relative_to(source).parts)
    )
    if not documents:
        parser.error("找不到 Markdown、TXT、HTML 或 Word（.docx）文稿。")

    claimed = {file_key(Path(INDEX_NAME))}
    plan = []
    for document in documents:
        relative = document.relative_to(source)
        destination = relative.with_suffix(".md")
        if any(file_key(path) in claimed for path in (destination, *destination.parents)):
            parser.error(f"输出文件重名 {relative}。请先给其中一份原稿改名。")
        claimed.add(file_key(destination))
        plan.append((document, destination))
    for _, destination in plan:
        if any(file_key(parent) in claimed for parent in destination.parents):
            parser.error(f"输出目录与文件重名 {destination.parent}。")

    converter = None
    if any(path.suffix.lower() in CONVERTED_FORMATS for path in documents):
        try:
            from markitdown import MarkItDown
        except ImportError:
            parser.error("处理 HTML 和 Word 需要安装依赖：python3 -m pip install markitdown")
        converter = MarkItDown(enable_plugins=False)
    if any(path.suffix.lower() == ".docx" for path in documents) and not shutil.which("textutil"):
        parser.error("处理 Word 需要 macOS 自带的 textutil。")

    output.mkdir(parents=True, exist_ok=False)
    completed = []
    failed = []
    for document, destination in plan:
        target = output / destination
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            suffix = document.suffix.lower()
            if suffix == ".md":
                shutil.copyfile(document, target)
            elif suffix == ".txt":
                target.write_text(document.read_text(encoding="utf-8-sig"), encoding="utf-8")
            else:
                if suffix == ".docx":
                    html = subprocess.run(
                        ["textutil", "-format", "docx", "-convert", "html", "-stdout", str(document)],
                        check=True, capture_output=True, timeout=60,
                    ).stdout
                    result = converter.convert_stream(io.BytesIO(html), file_extension=".html")
                else:
                    result = converter.convert_local(document, file_extension=suffix)
                content = result.text_content
                if not content.strip():
                    raise ValueError("没有读到正文")
                target.write_text(content.rstrip() + "\n", encoding="utf-8")
        except Exception as exc:
            target.unlink(missing_ok=True)
            details = str(exc).splitlines()
            reason = details[0] if details else type(exc).__name__
            failed.append((document.relative_to(source), reason))
            continue
        completed.append(destination)

    write_index(output, completed, failed)
    print(f"成功 {len(completed)} 份，失败 {len(failed)} 份。索引位于 {output / INDEX_NAME}")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
