"""Say Hello Telegram bot entry point."""

import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand, ErrorEvent
import uvicorn
from admin.health import create_health_app
from bot.handlers import (
    admin,
    discovery,
    matching,
    messaging,
    profile,
    registration,
    reports,
    settings,
    start,
)
from bot.middlewares import (
    AccessControlMiddleware,
    DuplicateUpdateMiddleware,
    RateLimitMiddleware,
)
from core import load_settings, setup_logging
from database import (
    PostgresDatabase,
    PostgresRepository,
    SqliteDatabase,
    SqliteRepository,
)
from services import (
    MatchingService,
    MessagingService,
    ModerationService,
    SessionService,
    UserService,
)

logger = logging.getLogger("say_hello")


async def _run_health_server(app, host: str, port: int) -> None:
    config = uvicorn.Config(app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config)
    await server.serve()


async def main() -> None:
    cfg = load_settings()
    setup_logging(cfg.log_level)

    if not cfg.bot_token or cfg.bot_token == "your_SAY_HELLO_BOT_TOKEN_here":
        raise SystemExit(
            "SAY_HELLO_BOT_TOKEN is not set. Copy .env.example to .env and add your BotFather token."
        )

    if cfg.database_url:
        db = PostgresDatabase(cfg.database_url)
        await db.connect()
        repo = PostgresRepository(db)
        logger.info("Connected to PostgreSQL (Supabase)")
    else:
        db = SqliteDatabase(cfg.sqlite_path)
        await db.connect()
        repo = SqliteRepository(db)
        logger.info("Connected to local SQLite (%s)", cfg.sqlite_path)

    user_service = UserService(repo)
    matching_service = MatchingService(repo, stale_seconds=cfg.queue_stale_seconds)
    session_service = SessionService(repo)
    moderation_service = ModerationService(allow_links=cfg.allow_links)
    messaging_service = MessagingService(
        session_service, moderation_service, allow_documents=cfg.allow_documents
    )

    cleared = await matching_service.recover_on_startup()
    if cleared:
        logger.info("Cleared %d stale queue entries on startup", cleared)

    bot = Bot(token=cfg.bot_token)
    dp = Dispatcher()

    dp["repo"] = repo
    dp["user_service"] = user_service
    dp["matching_service"] = matching_service
    dp["session_service"] = session_service
    dp["messaging_service"] = messaging_service
    dp["admin_ids"] = cfg.admin_ids
    dp["default_access_mode"] = cfg.access_mode
    dp["report_cooldown_seconds"] = cfg.report_cooldown_seconds

    allowed_test_ids = cfg.admin_ids | cfg.test_user_ids
    dp.update.outer_middleware(DuplicateUpdateMiddleware())
    dp.message.middleware(
        AccessControlMiddleware(repo, cfg.access_mode, allowed_test_ids)
    )
    dp.callback_query.middleware(
        AccessControlMiddleware(repo, cfg.access_mode, allowed_test_ids)
    )
    dp.message.middleware(RateLimitMiddleware(cfg.message_rate_limit_seconds))

    dp.include_router(admin.router)
    dp.include_router(start.router)
    dp.include_router(registration.router)
    dp.include_router(profile.router)
    dp.include_router(settings.router)
    dp.include_router(discovery.router)
    dp.include_router(reports.router)
    dp.include_router(matching.router)
    dp.include_router(messaging.router)

    @dp.error()
    async def on_error(event: ErrorEvent) -> bool:
        logger.exception("Unhandled update error: %s", event.exception)
        return True

    await bot.set_my_commands(
        [
            BotCommand(command="start", description="🏠 Open main menu"),
            BotCommand(command="profile", description="👤 View your profile"),
            BotCommand(command="newchat", description="💬 Start new chat"),
            BotCommand(command="online", description="🟢 See online & queue counts"),
            BotCommand(command="help", description="❓ How it works"),
            BotCommand(command="link_anon", description="👀 Get your anonymous Chat link"),
        ]
    )

    health_app = create_health_app(
        repo,
        bot=bot if cfg.webhook_url else None,
        dp=dp if cfg.webhook_url else None,
        webhook_secret=cfg.webhook_secret,
    )

    if cfg.webhook_url:
        webhook_endpoint = f"{cfg.webhook_url}/webhook"
        await bot.set_webhook(
            url=webhook_endpoint,
            secret_token=cfg.webhook_secret or None,
            drop_pending_updates=False,
        )
        logger.info("Webhook mode active on %s (%s:%s)", webhook_endpoint, cfg.health_host, cfg.health_port)
        try:
            await _run_health_server(health_app, cfg.health_host, cfg.health_port)
        finally:
            await db.close()
            await bot.session.close()
        return

    health_task = asyncio.create_task(
        _run_health_server(health_app, cfg.health_host, cfg.health_port)
    )
    logger.info("Say Hello bot starting polling...")
    try:
        await dp.start_polling(bot)
    finally:
        health_task.cancel()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
