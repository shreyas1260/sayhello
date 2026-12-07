"""Domain models for Say Hello."""

from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    id: int
    telegram_id: int
    nickname: str
    gender: str
    country: str
    age_confirmed: bool
    created_at: str
    updated_at: str
    last_seen: str
    account_status: str  # 'active' | 'banned' | 'deleted'
    age: int | None = None
    latitude: float | None = None
    longitude: float | None = None
    photo_file_id: str | None = None
    likes_count: int = 0
    like_active: bool = True
    same_age_search: bool = False
    silent_mode_until: str | None = None
    profile_view_alarm: bool = True
    profile_like_alarm: bool = True
    profile_completed_rewarded: bool = False
    anon_link_code: str | None = None
    coins: int = 0
    referred_by: int | None = None


@dataclass(frozen=True)
class UserPreferences:
    user_id: int
    preferred_gender: str  # 'any' | 'male' | 'female' | 'other'
    preferred_country: str
    interests: str
    matching_mode: str  # 'random' | 'preferences'


@dataclass(frozen=True)
class ChatSession:
    id: int
    user_one_id: int
    user_two_id: int
    started_at: str
    ended_at: str | None
    session_status: str  # 'active' | 'ended'
    end_reason: str | None
    secure_chat: bool = False


@dataclass(frozen=True)
class RelayedMessage:
    id: int
    session_id: int
    sender_id: int
    sender_message_id: int
    receiver_id: int
    receiver_message_id: int
    created_at: str


@dataclass(frozen=True)
class Report:
    id: int
    reporter_id: int
    reported_user_id: int
    session_id: int | None
    reason: str
    description: str
    status: str
    created_at: str


@dataclass(frozen=True)
class AdminStats:
    total_users: int
    active_users: int
    waiting_users: int
    active_chats: int
    completed_chats: int
    pending_reports: int
    banned_users: int
