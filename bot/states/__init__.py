"""FSM states for profile editing, settings, reporting, and broadcast confirmation."""

from aiogram.fsm.state import State, StatesGroup


class ProfileEditState(StatesGroup):
    waiting_nickname = State()
    waiting_country = State()


class SettingsEditState(StatesGroup):
    waiting_pref_country = State()
    waiting_interests = State()


class ReportState(StatesGroup):
    waiting_description = State()


class AppealState(StatesGroup):
    waiting_appeal_text = State()
