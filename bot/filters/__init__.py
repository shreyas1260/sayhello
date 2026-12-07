"""Custom aiogram filters (AdminFilter)."""

from aiogram.filters import BaseFilter
from aiogram.types import Message
from core.security import is_admin


class AdminFilter(BaseFilter):
    async def __call__(self, message: Message, admin_ids: frozenset[int]) -> bool:
        return bool(message.from_user and is_admin(message.from_user.id, admin_ids))
