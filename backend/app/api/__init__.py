"""API Layer — 路由层"""
from .config import router as config_router
from .wiki import router as wiki_router
from .query import router as query_router
from .compile import router as compile_router
from .logs import router as logs_router
from .ingest import router as ingest_router

__all__ = [
    "config_router",
    "wiki_router",
    "query_router",
    "compile_router",
    "logs_router",
    "ingest_router",
]
