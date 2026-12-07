"""Reply and inline keyboards for Say Hello."""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

BTN_FIND_SOMEONE = "🔍 Find Someone"
BTN_SETTINGS = "⚙️ Settings"
BTN_MY_PROFILE = "👤 My Profile"
BTN_HELP = "ℹ️ Help"
BTN_RULES = "📜 Rules"
BTN_CANCEL_SEARCH = "❌ Cancel Search"
BTN_NEXT = "⏭ Next"
BTN_STOP = "🛑 Stop"
BTN_REPORT = "🚩 Report"

CB_CONFIRM_18 = "hs_confirm_18"
CB_BROADEN_RANDOM = "hs_broaden_random"

# Profile & Settings callbacks
CB_EDIT_NICKNAME = "hs_edit_nick"
CB_EDIT_GENDER = "hs_edit_gender"
CB_EDIT_COUNTRY = "hs_edit_country"
CB_DELETE_PROFILE = "hs_delete_profile"
CB_DELETE_CONFIRM = "hs_delete_confirm"

CB_SET_PREF_GENDER = "hs_pref_gender"
CB_SET_PREF_COUNTRY = "hs_pref_country"
CB_SET_INTERESTS = "hs_set_interests"
CB_TOGGLE_MODE = "hs_toggle_mode"

REPORT_REASONS = (
    ("spam", "Spam"),
    ("harassment", "Harassment"),
    ("threats", "Threats"),
    ("inappropriate", "Inappropriate content"),
    ("impersonation", "Impersonation"),
    ("scams", "Scams"),
    ("other", "Other"),
)


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_FIND_SOMEONE)],
            [KeyboardButton(text=BTN_SETTINGS), KeyboardButton(text=BTN_MY_PROFILE)],
            [KeyboardButton(text=BTN_HELP), KeyboardButton(text=BTN_RULES)],
        ],
        resize_keyboard=True,
    )


def searching_keyboard(show_broaden: bool = False) -> ReplyKeyboardMarkup:
    rows = [[KeyboardButton(text=BTN_CANCEL_SEARCH)]]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def broaden_inline_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🌐 Switch to Random Matching",
                    callback_data=CB_BROADEN_RANDOM,
                )
            ]
        ]
    )


def chatting_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_NEXT), KeyboardButton(text=BTN_STOP)],
            [KeyboardButton(text=BTN_REPORT)],
        ],
        resize_keyboard=True,
    )


def age_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ I am 18+ and accept the Rules",
                    callback_data=CB_CONFIRM_18,
                )
            ]
        ]
    )


def profile_actions_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✏️ Nickname", callback_data=CB_EDIT_NICKNAME),
                InlineKeyboardButton(text="⚧ Gender", callback_data=CB_EDIT_GENDER),
            ],
            [
                InlineKeyboardButton(text="🌍 Country", callback_data=CB_EDIT_COUNTRY),
                InlineKeyboardButton(text="🗑 Delete Profile", callback_data=CB_DELETE_PROFILE),
            ],
        ]
    )


def gender_choice_keyboard(prefix: str) -> InlineKeyboardMarkup:
    options = ["male", "female", "other", "unspecified"] if prefix == "prof" else ["any", "male", "female", "other"]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=opt.title(), callback_data=f"{prefix}_g:{opt}")
                for opt in options
            ]
        ]
    )


def settings_keyboard(current_mode: str) -> InlineKeyboardMarkup:
    mode_label = (
        "🔀 Mode: Preferences (tap for Random)"
        if current_mode == "preferences"
        else "🎲 Mode: Random (tap for Preferences)"
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=mode_label, callback_data=CB_TOGGLE_MODE)],
            [
                InlineKeyboardButton(text="⚧ Preferred Gender", callback_data=CB_SET_PREF_GENDER),
                InlineKeyboardButton(text="🌍 Preferred Country", callback_data=CB_SET_PREF_COUNTRY),
            ],
            [InlineKeyboardButton(text="🏷 Interests", callback_data=CB_SET_INTERESTS)],
        ]
    )


def report_reasons_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=label, callback_data=f"rep_reason:{code}")]
        for code, label in REPORT_REASONS
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def report_block_keyboard(reason_code: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🚫 Submit Report & Block Stranger",
                    callback_data=f"rep_submit:block:{reason_code}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🚩 Submit Report Only",
                    callback_data=f"rep_submit:noblock:{reason_code}",
                )
            ],
        ]
    )
