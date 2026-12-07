# Security & Privacy

- **Identity Isolation:** Messages are delivered via Telegram `Bot.copy_message`, never `forward_message`. Telegram IDs and usernames are never sent to chat partners.
- **Credentials:** Loaded from `.env` only; `RedactingFilter` scrubs bot tokens and Postgres URIs from logs.
- **Moderation:** Rate limiting, duplicate `update_id` filtering, link blocking (`ALLOW_LINKS=false`), repeated-text flood check, abuse keyword check, and document restriction (`ALLOW_DOCUMENTS=false`).
- **Honest Limits:** Age confirmation is self-attestation. Chats are not end-to-end encrypted; Telegram and the platform operator process technical routing metadata. Message contents are not stored in the database.
