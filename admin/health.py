"""FastAPI health-check and optional Telegram webhook endpoint for Say Hello."""

from aiogram import Bot, Dispatcher
from aiogram.types import Update
from fastapi import FastAPI, Header, HTTPException, Request
from database.repository import Repository


def create_health_app(
    repo: Repository,
    bot: Bot | None = None,
    dp: Dispatcher | None = None,
    webhook_secret: str = "",
) -> FastAPI:
    app = FastAPI(title="Say Hello Health", docs_url=None, redoc_url=None)

    @app.get("/health")
    async def health() -> dict[str, object]:
        stats = await repo.get_admin_stats()
        return {
            "status": "ok",
            "waiting_users": stats.waiting_users,
            "active_chats": stats.active_chats,
        }

    if bot is not None and dp is not None:

        @app.post("/webhook")
        async def telegram_webhook(
            request: Request,
            x_telegram_bot_api_secret_token: str | None = Header(default=None),
        ) -> dict[str, bool]:
            if webhook_secret and x_telegram_bot_api_secret_token != webhook_secret:
                raise HTTPException(status_code=403, detail="Invalid webhook secret")
            payload = await request.json()
            update = Update.model_validate(payload, context={"bot": bot})
            await dp.feed_update(bot, update)
            return {"ok": True}

    return app
