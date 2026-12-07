"""FastAPI health-check endpoint for Say Hello."""

from fastapi import FastAPI
from database.repository import Repository


def create_health_app(repo: Repository) -> FastAPI:
    app = FastAPI(title="Say Hello Health", docs_url=None, redoc_url=None)

    @app.get("/health")
    async def health() -> dict[str, object]:
        stats = await repo.get_admin_stats()
        return {
            "status": "ok",
            "waiting_users": stats.waiting_users,
            "active_chats": stats.active_chats,
        }

    return app
