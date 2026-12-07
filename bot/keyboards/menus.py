"""Reply and inline keyboards for Say Hello (MeChat-style UX, no VIP)."""

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

# MeChat-style main menu buttons
BTN_NEW_CHAT = "New Anonymous Chat!"
BTN_BROWSE_PEOPLE = "Browse People"
BTN_NEARBY_PEOPLE = "Nearby People"

# Legacy aliases kept for backwards compatibility
BTN_FIND_SOMEONE = BTN_NEW_CHAT
BTN_SETTINGS = "⚙️ Settings"
BTN_MY_PROFILE = "👤 My Profile"
BTN_HELP = "ℹ️ Help"
BTN_RULES = "📜 Rules"
BTN_CANCEL_SEARCH = "❌ Cancel"
BTN_NEXT = "⏭ Next"
BTN_STOP = "End Chat"
BTN_REPORT = "🚩 Report"

# In-chat 4 buttons
BTN_SECURE_CHAT_OFF = "🔐 Secure Chat 🔐"
BTN_SECURE_CHAT_ON = "🔒 Secure Chat 🔒"
BTN_CONTACT_PROFILE = "◻ 👤 Contact Profile"
BTN_END_CHAT = "End Chat"
BTN_DELETE_MESSAGES = "🗑 Delete Messages"

BTN_SEND_LOCATION = "Click here to send location"
BTN_BACK = "🔙 Back"

CB_CONFIRM_18 = "hs_confirm_18"
CB_BROADEN_RANDOM = "hs_broaden_random"

# Chooser callbacks
CB_MATCH_RANDOM = "mc_match:random"
CB_MATCH_GUY = "mc_match:male"
CB_MATCH_GIRL = "mc_match:female"

# End chat confirmation
CB_END_CHAT_YES = "mc_end:yes"
CB_END_CHAT_NO = "mc_end:no"

# Profile & Edit Profile callbacks
CB_PROFILE_LIKERS = "mc_prof:likers"
CB_PROFILE_LIKE_TOGGLE = "mc_prof:like_toggle"
CB_PROFILE_CONTACTS = "mc_prof:contacts"
CB_PROFILE_BLOCKED = "mc_prof:blocked"
CB_PROFILE_ADV = "mc_prof:adv"
CB_PROFILE_EDIT = "mc_prof:edit"
CB_PROFILE_COMPLETE = "mc_prof:complete"

CB_EDIT_NICKNAME = "mc_edit:name"
CB_EDIT_GENDER = "mc_edit:gender"
CB_EDIT_AGE = "mc_edit:age"
CB_EDIT_COUNTRY = "mc_edit:location"
CB_EDIT_PHOTO = "mc_edit:photo"
CB_DELETE_PROFILE = "hs_delete_profile"
CB_DELETE_CONFIRM = "hs_delete_confirm"

# Advanced settings
CB_ADV_SILENT = "mc_adv:silent"
CB_ADV_VIEW_ALARM = "mc_adv:view_alarm"
CB_ADV_LIKE_ALARM = "mc_adv:like_alarm"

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
            [KeyboardButton(text=BTN_NEW_CHAT)],
            [KeyboardButton(text=BTN_BROWSE_PEOPLE), KeyboardButton(text=BTN_NEARBY_PEOPLE)],
        ],
        resize_keyboard=True,
    )


def searching_keyboard(show_broaden: bool = False) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=BTN_CANCEL_SEARCH)]],
        resize_keyboard=True,
    )


def chatting_keyboard(secure_chat: bool = False) -> ReplyKeyboardMarkup:
    sec_btn = BTN_SECURE_CHAT_ON if secure_chat else BTN_SECURE_CHAT_OFF
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=sec_btn), KeyboardButton(text=BTN_CONTACT_PROFILE)],
            [KeyboardButton(text=BTN_END_CHAT), KeyboardButton(text=BTN_DELETE_MESSAGES)],
        ],
        resize_keyboard=True,
    )


def location_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_SEND_LOCATION, request_location=True)],
            [KeyboardButton(text=BTN_BACK)],
        ],
        resize_keyboard=True,
    )


def back_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=BTN_BACK)]],
        resize_keyboard=True,
    )


def onboarding_gender_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="I'm 👩 Girl"), KeyboardButton(text="I'm 👨 Guy")]],
        resize_keyboard=True,
    )


def age_grid_keyboard() -> ReplyKeyboardMarkup:
    ages = [str(a) for a in range(13, 61)]
    rows = [
        [KeyboardButton(text=a) for a in ages[i : i + 6]]
        for i in range(0, len(ages), 6)
    ]
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def age_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Accept Rules & Continue",
                    callback_data=CB_CONFIRM_18,
                )
            ]
        ]
    )


def new_chat_chooser_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎲 Random (Free)", callback_data=CB_MATCH_RANDOM)],
            [
                InlineKeyboardButton(text="👨 Chat With Guy", callback_data=CB_MATCH_GUY),
                InlineKeyboardButton(text="👩 Chat With Girl", callback_data=CB_MATCH_GIRL),
            ],
        ]
    )


def end_chat_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="❌ End Chat", callback_data=CB_END_CHAT_YES),
                InlineKeyboardButton(text="🔙 Continue Chat", callback_data=CB_END_CHAT_NO),
            ]
        ]
    )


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


def profile_card_keyboard(like_active: bool, is_complete: bool) -> InlineKeyboardMarkup:
    like_label = "Like (Active ✅)" if like_active else "Like (Paused ⏸)"
    rows = [
        [
            InlineKeyboardButton(text="View Likers ❤️", callback_data=CB_PROFILE_LIKERS),
            InlineKeyboardButton(text=like_label, callback_data=CB_PROFILE_LIKE_TOGGLE),
        ],
        [
            InlineKeyboardButton(text="👫 Contact List", callback_data=CB_PROFILE_CONTACTS),
            InlineKeyboardButton(text="🚫 Blocked Users", callback_data=CB_PROFILE_BLOCKED),
        ],
        [InlineKeyboardButton(text="⚙️ Advanced Settings ⚙️", callback_data=CB_PROFILE_ADV)],
        [InlineKeyboardButton(text="📝 Edit Profile Information", callback_data=CB_PROFILE_EDIT)],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def edit_profile_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Change Name", callback_data=CB_EDIT_NICKNAME),
                InlineKeyboardButton(text="Change Gender", callback_data=CB_EDIT_GENDER),
            ],
            [
                InlineKeyboardButton(text="Change Age", callback_data=CB_EDIT_AGE),
                InlineKeyboardButton(text="Change Location", callback_data=CB_EDIT_COUNTRY),
            ],
            [InlineKeyboardButton(text="Change Photo", callback_data=CB_EDIT_PHOTO)],
        ]
    )


def profile_actions_keyboard() -> InlineKeyboardMarkup:
    return edit_profile_keyboard()


def gender_choice_keyboard(prefix: str) -> InlineKeyboardMarkup:
    if prefix == "prof":
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="👩 I'm Girl", callback_data="prof_g:female"),
                    InlineKeyboardButton(text="👨 I'm Guy", callback_data="prof_g:male"),
                ]
            ]
        )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=opt.title(), callback_data=f"{prefix}_g:{opt}")
                for opt in ("any", "male", "female", "other")
            ]
        ]
    )


def contact_profile_keyboard(target_user_id: int, likes_count: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"😍 {likes_count}", callback_data=f"cact:like:{target_user_id}"
                ),
                InlineKeyboardButton(
                    text="💌 Direct Message", callback_data=f"cact:dm:{target_user_id}"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="💬 Chat Request", callback_data=f"cact:req:{target_user_id}"
                ),
                InlineKeyboardButton(
                    text="➕ Add to Contacts", callback_data=f"cact:add:{target_user_id}"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🔒 Block User", callback_data=f"cact:block:{target_user_id}"
                ),
                InlineKeyboardButton(
                    text="🚫 Report User", callback_data=f"cact:report:{target_user_id}"
                ),
            ],
        ]
    )


def advanced_settings_keyboard(user) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔕 Silent Mode", callback_data=CB_ADV_SILENT)],
            [InlineKeyboardButton(text="⚖️ Chat Request Filter", callback_data="mc_adv:filter")],
            [InlineKeyboardButton(text="❌ Delete Account ❌", callback_data=CB_DELETE_PROFILE)],
            [InlineKeyboardButton(text="⚙️ Set Alarms 🔔", callback_data="mc_adv:alarms")],
        ]
    )


def alarms_keyboard(user) -> InlineKeyboardMarkup:
    v_label = "Profile View Alarm: ON ✅" if user.profile_view_alarm else "Profile View Alarm: OFF"
    l_label = "Profile Like Alarm: ON ✅" if user.profile_like_alarm else "Profile Like Alarm: OFF"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=v_label, callback_data=CB_ADV_VIEW_ALARM)],
            [InlineKeyboardButton(text=l_label, callback_data=CB_ADV_LIKE_ALARM)],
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


def browse_categories_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🟢 Ready to Chat", callback_data="browse:ready"),
                InlineKeyboardButton(text="🆕 New Members", callback_data="browse:new"),
            ],
            [
                InlineKeyboardButton(text="❤️ Popular People", callback_data="browse:popular"),
            ],
        ]
    )


def nearby_gender_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="👨 Guys", callback_data="nearby:male"),
                InlineKeyboardButton(text="👩 Girls", callback_data="nearby:female"),
            ],
            [InlineKeyboardButton(text="🌐 Show Everyone", callback_data="nearby:any")],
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
