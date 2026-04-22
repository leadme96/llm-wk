"""Wiki API — 知识图谱数据 + 条目内容"""
import re
import sys
from pathlib import Path

import yaml
from fastapi import APIRouter, HTTPException

router = APIRouter()

ROOT = Path(__file__).resolve().parent.parent.parent.parent
WIKI_DIR = ROOT / "wiki"
sys.path.insert(0, str(ROOT))


def _parse_frontmatter(content: str) -> tuple[dict, str]:
    if content.startswith("---"):
        end = content.find("\n---", 3)
        if end != -1:
            try:
                meta = yaml.safe_load(content[3:end]) or {}
            except Exception:
                meta = {}
            return meta, content[end + 4:].lstrip()
    return {}, content


def _extract_links(content: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r'\[\[(.+?)\]\]', content)))


def _entry_type(meta: dict, body_preview: str = "") -> str:
    tags = meta.get("tags", [])
    if isinstance(tags, list) and "stub" in tags:
        return "stub"
    if "待补充" in body_preview[:200]:
        return "stub"
    if meta.get("source_type") == "answer":
        return "answer"
    return "entry"


@router.get("/wiki/graph")
async def get_graph():
    """返回图谱数据"""
    nodes = []
    edges = []
    entry_names: set[str] = set()

    if not WIKI_DIR.exists():
        return {"nodes": [], "edges": []}

    for md in WIKI_DIR.glob("*.md"):
        if md.name == "INDEX.md":
            continue
        entry_names.add(md.stem)

    answers_dir = WIKI_DIR / "answers"
    if answers_dir.exists():
        for md in answers_dir.glob("*.md"):
            entry_names.add(f"answers/{md.stem}")

    link_counts: dict[str, int] = {}
    for md in WIKI_DIR.glob("*.md"):
        if md.name == "INDEX.md":
            continue
        content = md.read_text(encoding="utf-8", errors="ignore")
        meta, body = _parse_frontmatter(content)
        links = _extract_links(content)

        for lk in links:
            link_counts[lk] = link_counts.get(lk, 0) + 1

        node_type = _entry_type(meta, body)
        desc = ""
        for line in body.splitlines():
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("-") and not line.startswith(">"):
                desc = line[:80]
                break

        nodes.append({
            "id": md.stem,
            "label": md.stem,
            "type": node_type,
            "description": desc,
            "link_count": len(links),
        })

        for lk in links:
            if lk in entry_names:
                edges.append({"source": md.stem, "target": lk})

    if answers_dir.exists():
        for md in answers_dir.glob("*.md"):
            content = md.read_text(encoding="utf-8", errors="ignore")
            meta, body = _parse_frontmatter(content)
            q = meta.get("question", md.stem)[:60]
            nodes.append({
                "id": f"answers/{md.stem}",
                "label": q,
                "type": "answer",
                "description": q,
                "link_count": 0,
            })

    for node in nodes:
        node["cited_count"] = link_counts.get(node["id"], 0)

    return {"nodes": nodes, "edges": edges}


def _normalize_name(name: str) -> str:
    """规范化条目名称：空格 <-> 下划线 互相转换"""
    return name.replace(" ", "_")


def _find_entry_file(name: str) -> Path | None:
    """查找条目文件，支持空格和下划线两种格式"""
    # 尝试原始名称
    md_path = WIKI_DIR / (name + ".md")
    if md_path.exists():
        return md_path

    # 尝试将空格转换为下划线
    normalized = _normalize_name(name)
    if normalized != name:
        md_path = WIKI_DIR / (normalized + ".md")
        if md_path.exists():
            return md_path

    # 尝试将下划线转换为空格
    with_spaces = name.replace("_", " ")
    if with_spaces != name:
        md_path = WIKI_DIR / (with_spaces + ".md")
        if md_path.exists():
            return md_path

    return None


@router.get("/wiki/entry/{name:path}")
async def get_entry(name: str):
    """返回条目内容"""
    if not WIKI_DIR.exists():
        raise HTTPException(404, "Wiki directory not found")

    # 处理 answers 目录
    if name.startswith("answers/"):
        answer_name = name[8:]
        md_path = _find_entry_file(f"answers/{answer_name}")
        if md_path is None:
            # 尝试 answers 目录下查找
            md_path = WIKI_DIR / "answers" / (answer_name + ".md")
            if not md_path.exists():
                md_path = WIKI_DIR / "answers" / (_normalize_name(answer_name) + ".md")
        if not md_path.exists():
            raise HTTPException(404, f"Entry '{name}' not found")
        allowed_root = (WIKI_DIR / "answers").resolve()
    else:
        md_path = _find_entry_file(name)
        if md_path is None:
            raise HTTPException(404, f"Entry '{name}' not found")
        allowed_root = WIKI_DIR.resolve()

    try:
        md_path = md_path.resolve()
        if not md_path.is_relative_to(allowed_root):
            raise HTTPException(403, "Access denied")
    except ValueError:
        raise HTTPException(400, "Invalid entry name")

    # 使用实际文件名作为条目名
    actual_name = md_path.stem
    if md_path.parent.name == "answers":
        actual_name = f"answers/{actual_name}"

    content = md_path.read_text(encoding="utf-8", errors="ignore")
    meta, body = _parse_frontmatter(content)
    links = _extract_links(body)

    # 查找 backlinks（支持空格和下划线两种格式）
    backlinks = []
    for other in WIKI_DIR.glob("*.md"):
        if other.name == "INDEX.md" or other == md_path:
            continue
        other_content = other.read_text(encoding="utf-8", errors="ignore")
        # 同时匹配空格和下划线版本
        if f"[[{actual_name}]]" in other_content or f"[[{name}]]" in other_content:
            backlinks.append(other.stem)

    html_body = re.sub(
        r'\[\[(.+?)\]\]',
        r'<span class="wiki-link" data-entry="\1">[[\1]]</span>',
        body
    )

    return {
        "name": actual_name,
        "label": meta.get("title", actual_name) if "title" in meta else actual_name,
        "frontmatter": meta,
        "body_md": body,
        "body_html": html_body,
        "links": links,
        "backlinks": backlinks,
    }


@router.get("/wiki/index")
async def get_index():
    """列出所有条目"""
    if not WIKI_DIR.exists():
        return {"entries": [], "total": 0}

    entries = []
    for md in sorted(WIKI_DIR.glob("*.md")):
        if md.name == "INDEX.md":
            continue
        content = md.read_text(encoding="utf-8", errors="ignore")
        meta, body = _parse_frontmatter(content)
        desc = ""
        for line in body.splitlines():
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("-"):
                desc = line[:100]
                break
        entries.append({
            "name": md.stem,
            "description": desc,
            "link_count": len(_extract_links(content)),
            "source_count": len(meta.get("sources", [])) if isinstance(meta.get("sources"), list) else 0,
            "type": _entry_type(meta, body),
        })
    return {"entries": entries, "total": len(entries)}
