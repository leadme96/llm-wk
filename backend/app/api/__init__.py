"""API Layer — 路由层"""
from .config import router as config_router
from .wiki import router as wiki_router
from .query import router as query_router
from .compile import router as compile_router
from .logs import router as logs_router
from .ingest import router as ingest_router
from .chat import router as chat_router
from .confidence import router as confidence_router
from .graph import router as graph_router
from .memory import router as memory_router

__all__ = [
    "config_router",
    "wiki_router",
    "query_router",
    "compile_router",
    "logs_router",
    "ingest_router",
    "chat_router",
    "confidence_router",
    "graph_router",
    "memory_router",
]
