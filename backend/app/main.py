"""FastAPI application entrypoint and lifecycle management."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import Settings, get_settings
from app.rag.rag_pipeline import RAGPipeline


def create_app(
    *,
    settings: Settings | None = None,
    rag_pipeline: RAGPipeline | None = None,
) -> FastAPI:
    """Create and configure the DocuMind AI FastAPI application."""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if rag_pipeline is not None:
            app.state.rag_pipeline = rag_pipeline
        else:
            app.state.rag_pipeline = RAGPipeline(settings=resolved_settings)
        yield

    app = FastAPI(
        title="DocuMind AI API",
        version="0.1.0",
        description="Document-based RAG API powered by FastAPI, LangChain, ChromaDB, and Gemini.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)

    @app.get("/", tags=["DocuMind AI"])
    async def root_info() -> dict[str, str]:
        """Root API discovery metadata."""
        return {
            "service": "DocuMind AI API",
            "health": "/api/health",
            "docs": "/docs",
        }

    return app


app = create_app()
