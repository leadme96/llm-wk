"""置信度评分 API"""
import asyncio
import sys
from pathlib import Path
import yaml

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/entry", tags=["confidence"])

# 项目根目录
ROOT = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(ROOT))


class ConfidenceResponse(BaseModel):
    """置信度响应模型"""
    base_score: float
    source_type: str
    verified_count: int
    access_count: int
    last_accessed: str | None
    decay_factor: float
    locked: bool


class VerifyResponse(BaseModel):
    """验证响应模型"""
    verified_count: int
    message: str


def _get_entry_path(name: str) -> Path | None:
    """获取条目文件路径"""
    wiki_dir = ROOT / "wiki"
    # 尝试直接匹配
    entry_path = wiki_dir / f"{name}.md"
    if entry_path.exists():
        return entry_path
    # 尝试解码 URL
    import urllib.parse
    decoded = urllib.parse.unquote(name)
    entry_path = wiki_dir / f"{decoded}.md"
    if entry_path.exists():
        return entry_path
    return None


def _read_frontmatter(entry_path: Path) -> dict:
    """读取条目的 frontmatter"""
    content = entry_path.read_text(encoding="utf-8", errors="ignore")
    import re
    fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
    if fm_match:
        return yaml.safe_load(fm_match.group(1))
    return {}


def _write_frontmatter(entry_path: Path, frontmatter: dict) -> None:
    """写入条目的 frontmatter"""
    import re
    content = entry_path.read_text(encoding="utf-8", errors="ignore")
    fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)

    new_fm = yaml.dump(frontmatter, allow_unicode=True, sort_keys=False)
    if fm_match:
        body = content[fm_match.end():]
    else:
        body = content

    new_content = f"---\n{new_fm}---\n{body}"
    entry_path.write_text(new_content, encoding="utf-8")


@router.get("/{name}/confidence", response_model=ConfidenceResponse)
async def get_confidence(name: str):
    """
    获取条目的置信度详情。

    Args:
        name: 条目名称

    Returns:
        ConfidenceResponse: 置信度详情

    Raises:
        HTTPException: 条目不存在 (404)
    """
    entry_path = _get_entry_path(name)
    if not entry_path:
        raise HTTPException(status_code=404, detail="Entry not found")

    frontmatter = _read_frontmatter(entry_path)
    confidence = frontmatter.get("confidence", {})

    if not confidence:
        # 如果没有 confidence 字段，自动计算
        from tools.confidence import ConfidenceEngine
        engine = ConfidenceEngine()
        sources = frontmatter.get("sources", [])
        source_file = sources[0] if sources else name
        confidence = engine.create_confidence_field(source_file)

        # 写入更新
        frontmatter["confidence"] = confidence
        _write_frontmatter(entry_path, frontmatter)

    return ConfidenceResponse(
        base_score=confidence.get("base_score", 0.6),
        source_type=confidence.get("source_type", "unknown"),
        verified_count=confidence.get("verified_count", 0),
        access_count=confidence.get("access_count", 0),
        last_accessed=confidence.get("last_accessed"),
        decay_factor=confidence.get("decay_factor", 1.0),
        locked=confidence.get("locked", False),
    )


@router.post("/{name}/verify", response_model=VerifyResponse)
async def verify_entry(name: str):
    """
    手动验证条目，增加 verified_count。

    Args:
        name: 条目名称

    Returns:
        VerifyResponse: 验证后的信息

    Raises:
        HTTPException: 条目不存在 (404)
    """
    entry_path = _get_entry_path(name)
    if not entry_path:
        raise HTTPException(status_code=404, detail="Entry not found")

    frontmatter = _read_frontmatter(entry_path)
    confidence = frontmatter.get("confidence", {})

    # 增加 verified_count
    verified_count = confidence.get("verified_count", 0) + 1
    confidence["verified_count"] = verified_count

    # 更新 frontmatter
    frontmatter["confidence"] = confidence
    _write_frontmatter(entry_path, frontmatter)

    return VerifyResponse(
        verified_count=verified_count,
        message=f"Entry '{name}' verified successfully",
    )


@router.post("/{name}/access")
async def record_access(name: str):
    """
    记录访问，增加 access_count 并更新 last_accessed。

    Args:
        name: 条目名称

    Returns:
        dict: 访问后的信息

    Raises:
        HTTPException: 条目不存在 (404)
    """
    entry_path = _get_entry_path(name)
    if not entry_path:
        raise HTTPException(status_code=404, detail="Entry not found")

    frontmatter = _read_frontmatter(entry_path)
    confidence = frontmatter.get("confidence", {})

    # 增加 access_count 和更新 last_accessed
    access_count = confidence.get("access_count", 0) + 1
    confidence["access_count"] = access_count
    confidence["last_accessed"] = asyncio.to_thread(
        lambda: __import__('datetime').datetime.now().isoformat()
    )

    # 更新 frontmatter
    frontmatter["confidence"] = confidence
    _write_frontmatter(entry_path, frontmatter)

    return {
        "access_count": access_count,
        "last_accessed": confidence["last_accessed"],
    }


@router.get("/stats")
async def get_all_stats():
    """
    获取所有条目的置信度统计。

    Returns:
        dict: 统计信息
    """
    from tools.confidence import get_confidence_stats

    def _get_stats():
        return get_confidence_stats(str(ROOT / "wiki"))

    stats = await asyncio.to_thread(_get_stats)
    return stats


@router.post("/{name}/decay")
async def apply_decay(name: str):
    """
    手动触发单个条目的衰减。

    Args:
        name: 条目名称

    Returns:
        dict: 衰减前后的置信度

    Raises:
        HTTPException: 条目不存在 (404)
    """
    entry_path = _get_entry_path(name)
    if not entry_path:
        raise HTTPException(status_code=404, detail="Entry not found")

    def _decay():
        import re
        from datetime import datetime
        from tools.forgetting import ForgettingEngine

        content = entry_path.read_text(encoding="utf-8", errors="ignore")
        fm_match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
        if not fm_match:
            return {"old": None, "new": None, "message": "No frontmatter"}

        frontmatter = yaml.safe_load(fm_match.group(1))
        conf = frontmatter.get("confidence", {})
        old_score = conf.get("base_score", 0.6)

        # 计算衰减
        engine = ForgettingEngine()
        last_accessed = conf.get("last_accessed")
        if last_accessed:
            try:
                last_access_dt = datetime.fromisoformat(last_accessed)
                hours_since = (datetime.now() - last_access_dt).total_seconds() / 3600
            except Exception:
                hours_since = 720
        else:
            hours_since = 720

        new_score = engine.apply_decay(frontmatter, hours_since)

        # 更新 frontmatter
        frontmatter["confidence"]["base_score"] = round(new_score, 2)
        frontmatter["confidence"]["decay_factor"] = round(new_score / old_score if old_score > 0 else 1, 2)

        new_fm = yaml.dump(frontmatter, allow_unicode=True, sort_keys=False)
        new_content = f"---\n{new_fm}---\n{content[fm_match.end():]}"
        entry_path.write_text(new_content, encoding="utf-8")

        return {"old": old_score, "new": round(new_score, 2)}

    result = await asyncio.to_thread(_decay)
    return result
