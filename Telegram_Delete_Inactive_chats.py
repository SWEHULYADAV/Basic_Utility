import asyncio
import getpass
import json
import os
from datetime import datetime, timedelta

from pyrogram import Client
from pyrogram.enums import ChatType
from pyrogram.errors import FloodWait, RPCError
from pyrogram.raw.functions.messages import DeleteChat, DeleteHistory
from tqdm import tqdm


SESSION_NAME = "inactive_cleanup_session"
INACTIVITY_DAYS = 180


def load_credentials() -> tuple[int, str]:
    api_id = os.getenv("TELEGRAM_API_ID") or input("Enter Telegram API ID: ").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH") or getpass.getpass("Enter Telegram API Hash: ").strip()

    try:
        return int(api_id), api_hash
    except ValueError as exc:
        raise SystemExit("Telegram API ID must be a number.") from exc


async def safe_remove(app: Client, dialog) -> None:
    chat = dialog.chat
    try:
        if chat.type in (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.CHANNEL):
            await app.leave_chat(chat.id, delete=True)
        else:
            peer = await app.resolve_peer(chat.id)
            await app.invoke(DeleteHistory(peer=peer, max_id=0, just_clear=True))
            await app.invoke(DeleteChat(chat_id=chat.id))
    except FloodWait as exc:
        print(f"\nFloodWait {exc.value}s, waiting...", flush=True)
        await asyncio.sleep(exc.value + 1)
        await safe_remove(app, dialog)
    except RPCError as exc:
        print(f"\nRPCError on {chat.id}: {exc}", flush=True)


async def main() -> None:
    api_id, api_hash = load_credentials()
    app = Client(SESSION_NAME, api_id=api_id, api_hash=api_hash)
    threshold_date = datetime.now() - timedelta(days=INACTIVITY_DAYS)
    removed = []

    async with app:
        dialogs = [dialog async for dialog in app.get_dialogs()]
        total = len(dialogs)
        print(f"Starting cleanup: total {total} dialogs\n")

        for dialog in tqdm(dialogs, ncols=80):
            chat = dialog.chat
            last_date = dialog.top_message.date if dialog.top_message else None
            is_deleted_user = getattr(chat, "is_deleted", False)
            is_self_chat = getattr(chat, "is_self", False)
            is_stale = bool(last_date and last_date < threshold_date)

            if is_self_chat:
                continue

            if is_deleted_user or is_stale:
                reason = "DeletedAccount" if is_deleted_user else f"Inactive>{INACTIVITY_DAYS}d"
                removed.append(
                    {
                        "id": chat.id,
                        "type": chat.type.value,
                        "title": chat.title or chat.first_name or "",
                        "last_message_date": last_date.isoformat() if last_date else None,
                        "deleted_user": is_deleted_user,
                        "inactive": is_stale,
                        "reason": reason,
                    }
                )
                await safe_remove(app, dialog)

            await asyncio.sleep(0.05)

    with open("removed_dialogs.json", "w", encoding="utf-8") as file_obj:
        json.dump(removed, file_obj, indent=2, ensure_ascii=False)

    print(f"\nCleanup complete. {len(removed)} dialogs removed.")


if __name__ == "__main__":
    asyncio.run(main())
