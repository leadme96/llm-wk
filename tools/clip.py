"""网页抓取工具 - 使用 markitdown 将网页/PDF 内容保存到 raw 目录"""
import re
import sys
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
import tempfile

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

RAW_DIR = ROOT / "raw" / "articles"
RAW_DIR.mkdir(parents=True, exist_ok=True)


def sanitize_filename(name: str) -> str:
    """清理文件名"""
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    name = name.strip()
    name = re.sub(r'\s+', '_', name)
    if len(name) > 80:
        name = name[:80]
    return name


def extract_title_from_markdown(markdown: str) -> str:
    """从 Markdown 中提取标题"""
    # 查找第一个 # 标题
    match = re.search(r'^#\s+(.+)$', markdown, re.MULTILINE)
    if match:
        title = match.group(1).strip()
        # 清理标题中的链接和锚点
        title = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', title)
        title = re.sub(r'\[.+?\]', '', title)
        return title.strip()
    return "Untitled"


def convert_with_markitdown(source: str, is_url: bool = True) -> dict:
    """使用 markitdown 转换内容"""
    try:
        from markitdown import MarkItDown

        md = MarkItDown()

        if is_url:
            result = md.convert_url(source)
        else:
            result = md.convert(source)

        return {
            "success": True,
            "markdown": result.text_content,
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
        }


def run_clip(url: str, output: str | None = None) -> dict:
    """抓取网页并保存到 raw 目录"""
    print(f"正在抓取: {url}")

    # 使用 markitdown 转换
    result = convert_with_markitdown(url, is_url=True)

    if not result["success"]:
        print(f"转换失败: {result['error']}")
        return {
            "success": False,
            "error": result["error"],
            "url": url,
        }

    markdown = result["markdown"]

    # 添加来源信息
    title = extract_title_from_markdown(markdown)
    header = f"""# {title}

> 来源: {url}
> 抓取时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

"""
    markdown = header + markdown

    # 生成文件名
    if output:
        filename = sanitize_filename(output)
    else:
        parsed = urlparse(url)
        domain = parsed.netloc.replace('www.', '').split('.')[0]
        filename = f"{domain}_{sanitize_filename(title)}"

    if not filename.endswith(".md"):
        filename += ".md"

    # 保存文件
    filepath = RAW_DIR / filename
    filepath.write_text(markdown, encoding="utf-8")

    print(f"已保存: raw/articles/{filename}")
    print(f"标题: {title}")
    print(f"大小: {len(markdown)} 字符")

    return {
        "success": True,
        "filepath": str(filepath),
        "filename": filename,
        "title": title,
        "chars": len(markdown),
    }


def run_clip_file(file_path: str, output: str | None = None) -> dict:
    """转换本地文件（PDF、Office 等）并保存到 raw 目录"""
    source_path = Path(file_path)

    if not source_path.exists():
        print(f"文件不存在: {file_path}")
        return {"success": False, "error": "文件不存在"}

    print(f"正在转换: {file_path}")

    # 使用 markitdown 转换
    result = convert_with_markitdown(str(source_path), is_url=False)

    if not result["success"]:
        print(f"转换失败: {result['error']}")
        return {
            "success": False,
            "error": result["error"],
            "file_path": file_path,
        }

    markdown = result["markdown"]

    # 添加来源信息
    title = extract_title_from_markdown(markdown)
    header = f"""# {title}

> 来源: {source_path.name}
> 转换时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

"""
    markdown = header + markdown

    # 生成文件名
    if output:
        filename = sanitize_filename(output)
    else:
        filename = sanitize_filename(source_path.stem)

    if not filename.endswith(".md"):
        filename += ".md"

    # 保存文件
    filepath = RAW_DIR / filename
    filepath.write_text(markdown, encoding="utf-8")

    print(f"已保存: raw/articles/{filename}")
    print(f"标题: {title}")
    print(f"大小: {len(markdown)} 字符")

    return {
        "success": True,
        "filepath": str(filepath),
        "filename": filename,
        "title": title,
        "chars": len(markdown),
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="网页/PDF 抓取转换工具")
    parser.add_argument("source", help="要抓取的 URL 或本地文件路径")
    parser.add_argument("-o", "--output", help="输出文件名")

    args = parser.parse_args()

    # 判断是 URL 还是本地文件
    if args.source.startswith(('http://', 'https://')):
        run_clip(args.source, args.output)
    else:
        run_clip_file(args.source, args.output)
