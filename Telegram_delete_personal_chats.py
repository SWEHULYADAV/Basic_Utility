import asyncio
import getpass
import json
import os

from pyrogram import Client
from pyrogram.enums import ChatType
from pyrogram.errors import FloodWait, RPCError
from pyrogram.raw.functions.messages import DeleteChat, DeleteHistory
from tqdm import tqdm


SESSION_NAME = "personal_cleanup_session"


def load_credentials() -> tuple[int, str]:
    api_id = os.getenv("TELEGRAM_API_ID") or input("Enter Telegram API ID: ").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH") or getpass.getpass("Enter Telegram API Hash: ").strip()

    try:
        return int(api_id), api_hash
    except ValueError as exc:
        raise SystemExit("Telegram API ID must be a number.") from exc


async def safe_delete(app: Client, chat) -> None:
    try:
        peer = await app.resolve_peer(chat.id)
        await app.invoke(DeleteHistory(peer=peer, max_id=0, just_clear=True))
        await app.invoke(DeleteChat(chat_id=chat.id))
    except FloodWait as exc:
        print(f"\nFloodWait {exc.value}s, sleeping...", flush=True)
        await asyncio.sleep(exc.value + 1)
        await safe_delete(app, chat)
    except RPCError as exc:
        print(f"\nRPCError at {chat.id}: {exc}", flush=True)


async def main() -> None:
    api_id, api_hash = load_credentials()
    app = Client(SESSION_NAME, api_id=api_id, api_hash=api_hash)
    deleted = []

    async with app:
        dialogs = [dialog async for dialog in app.get_dialogs()]
        total = len(dialogs)
        print(f"Total {total} dialogs to check.\n")

        for dialog in tqdm(dialogs, ncols=80, desc="Deleting Personal Chats"):
            chat = dialog.chat
            is_deleted = getattr(chat, "is_deleted", False)
            is_self_chat = getattr(chat, "is_self", False)

            if chat.type == ChatType.PRIVATE and not is_deleted and not is_self_chat:
                deleted.append(
                    {
                        "id": chat.id,
                        "title": chat.title or chat.first_name or "",
                        "username": chat.username or "",
                    }
                )
                await safe_delete(app, chat)

            await asyncio.sleep(0.05)

    with open("deleted_personal_chats.json", "w", encoding="utf-8") as file_obj:
        json.dump(deleted, file_obj, indent=2, ensure_ascii=False)

    print(f"\nDeleted {len(deleted)} personal chats successfully!")


if __name__ == "__main__":
    asyncio.run(main())
