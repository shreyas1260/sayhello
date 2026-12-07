"""FSM states for profile editing, settings, reporting, direct messages, and appeals."""

from aiogram.fsm.state import State, StatesGroup


class OnboardingState(StatesGroup):
    waiting_gender = State()
    waiting_age = State()
    waiting_name = State()


class ProfileEditState(StatesGroup):
    waiting_nickname = State()
    waiting_age = State()
    waiting_country = State()
    waiting_photo = State()


class SettingsEditState(StatesGroup):
    waiting_pref_country = State()
    waiting_interests = State()


class ReportState(StatesGroup):
    waiting_description = State()


class AppealState(StatesGroup):
    waiting_appeal_text = State()


class DirectMessageState(StatesGroup):
    waiting_dm_text = State()
    waiting_anon_link_msg = State()
