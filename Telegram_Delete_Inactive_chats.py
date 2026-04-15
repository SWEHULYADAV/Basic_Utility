import asyncio
import json
from datetime import datetime, timedelta

from pyrogram import Client
from pyrogram.enums import ChatType
from pyrogram.errors import FloodWait, RPCError
from pyrogram.raw.functions.messages import DeleteHistory, DeleteChat
from tqdm import tqdm  # pip install tqdm

# 1) Apni API credentials
API_ID   = 20485709
API_HASH = "7262603514c63e3f82495b934f7396ed"

# 2) Init Client
app = Client("cleanup_session", api_id=API_ID, api_hash=API_HASH)

# 3) Threshold: 6 mahine ≈ 180 din
INACTIVITY_DAYS = 1 * 30
threshold_date  = datetime.now() - timedelta(days=INACTIVITY_DAYS)

async def safe_remove(dialog):
    chat = dialog.chat
    try:
        if chat.type in (ChatType.GROUP, ChatType.SUPERGROUP, ChatType.CHANNEL):
            # Groups/Channels
            await app.leave_chat(chat.id, delete=True)
        else:
            # Private/Bot chats
            peer = await app.resolve_peer(chat.id)
            # 1) History clear
            await app.invoke(
                DeleteHistory(
                    peer=peer,
                    max_id=0,
                    just_clear=True
                )
            )
            # 2) Dialog delete
            await app.invoke(
                DeleteChat(chat_id=chat.id)
            )
    except FloodWait as e:
        print(f"\n⚠️ FloodWait {e.value}s, waiting...", flush=True)
        await asyncio.sleep(e.value + 1)
        await safe_remove(dialog)
    except RPCError as e:
        print(f"\n❌ RPCError on {chat.id}: {e}", flush=True)

async def main():
    removed = []

    async with app:
        dialogs = [d async for d in app.get_dialogs()]
        total = len(dialogs)
        print(f"🚀 Starting cleanup: total {total} dialogs\n")

        for dialog in tqdm(dialogs, ncols=80):
            chat = dialog.chat
            last_date = dialog.top_message.date if dialog.top_message else None

            is_deleted_user = getattr(chat, "is_deleted", False)
            is_stale        = bool(last_date and last_date < threshold_date)

            if is_deleted_user or is_stale:
                reason = "DeletedAccount" if is_deleted_user else "Inactive>6mo"
                # record before deleting
                removed.append({
                    "id":                chat.id,
                    "type":              chat.type.value,
                    "title":             chat.title or chat.first_name or "",
                    "last_message_date": last_date.isoformat() if last_date else None,
                    "deleted_user":      is_deleted_user,
                    "inactive":          is_stale,
                    "reason":            reason
                })
                # remove it
                await safe_remove(dialog)

            # halki si pause taaki flood limit na lage
            await asyncio.sleep(0.05)

    # JSON me save kar do
    with open("removed_dialogs.json", "w", encoding="utf-8") as f:
        json.dump(removed, f, indent=2, ensure_ascii=False)

    print(f"\n🎉 Cleanup complete. {len(removed)} dialogs removed.")

if __name__ == "__main__":
    app.run(main())
