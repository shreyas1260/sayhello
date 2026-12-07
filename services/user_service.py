"""User registration, profile, and preference management."""

from core.security import sanitize_text
from database.models import User, UserPreferences
from database.repository import Repository

VALID_GENDERS = {"unspecified", "male", "female", "other"}
VALID_PREF_GENDERS = {"any", "male", "female", "other"}
VALID_MODES = {"random", "preferences"}


class UserService:
    def __init__(self, repo: Repository) -> None:
        self._repo = repo

    async def register_or_get(self, telegram_id: int) -> tuple[User, bool]:
        return await self._repo.register_or_get_user(telegram_id)

    async def get_user(self, telegram_id: int) -> User | None:
        return await self._repo.get_user_by_telegram_id(telegram_id)

    async def confirm_age(self, telegram_id: int) -> User | None:
        return await self._repo.confirm_user_age(telegram_id)

    async def update_profile(
        self,
        telegram_id: int,
        nickname: str | None = None,
        gender: str | None = None,
        country: str | None = None,
        age: int | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        photo_file_id: str | None = None,
        same_age_search: bool | None = None,
        like_active: bool | None = None,
        profile_view_alarm: bool | None = None,
        profile_like_alarm: bool | None = None,
        silent_mode_until: str | None = None,
    ) -> User | None:
        clean_nick = sanitize_text(nickname, 32) if nickname is not None else None
        clean_country = sanitize_text(country, 32) if country is not None else None
        if gender is not None and gender not in VALID_GENDERS:
            raise ValueError(f"Invalid gender: {gender}")
        if age is not None and (age < 1 or age > 120):
            raise ValueError("Age must be between 1 and 120.")
        return await self._repo.update_profile(
            telegram_id,
            nickname=clean_nick,
            gender=gender,
            country=clean_country,
            age=age,
            latitude=latitude,
            longitude=longitude,
            photo_file_id=photo_file_id,
            same_age_search=same_age_search,
            like_active=like_active,
            profile_view_alarm=profile_view_alarm,
            profile_like_alarm=profile_like_alarm,
            silent_mode_until=silent_mode_until,
        )

    async def delete_profile(self, telegram_id: int) -> bool:
        return await self._repo.soft_delete_user(telegram_id)

    async def get_preferences(self, user_id: int) -> UserPreferences:
        return await self._repo.get_preferences(user_id)

    async def update_preferences(
        self,
        user_id: int,
        preferred_gender: str | None = None,
        preferred_country: str | None = None,
        interests: str | None = None,
        matching_mode: str | None = None,
    ) -> UserPreferences:
        if preferred_gender is not None and preferred_gender not in VALID_PREF_GENDERS:
            raise ValueError(f"Invalid preferred_gender: {preferred_gender}")
        if matching_mode is not None and matching_mode not in VALID_MODES:
            raise ValueError(f"Invalid matching_mode: {matching_mode}")
        clean_country = (
            sanitize_text(preferred_country, 32)
            if preferred_country is not None
            else None
        )
        clean_interests = (
            sanitize_text(interests, 128) if interests is not None else None
        )
        return await self._repo.update_preferences(
            user_id=user_id,
            preferred_gender=preferred_gender,
            preferred_country=clean_country,
            interests=clean_interests,
            matching_mode=matching_mode,
        )
