import asyncio
import json
from pyrogram import Client
from pyrogram.enums import ChatType
from pyrogram.errors import FloodWait, RPCError
from pyrogram.raw.functions.messages import DeleteHistory, DeleteChat
from tqdm import tqdm

# API credentials
API_ID = 20485709
API_HASH = "7262603514c63e3f82495b934f7396ed"

# Init Client
app = Client("cleanup_session", api_id=API_ID, api_hash=API_HASH)

async def safe_delete(chat):
    try:
        peer = await app.resolve_peer(chat.id)
        # Clear history
        await app.invoke(DeleteHistory(peer=peer, max_id=0, just_clear=True))
        # Delete dialog
        await app.invoke(DeleteChat(chat_id=chat.id))
    except FloodWait as e:
        print(f"\n⚠️ FloodWait {e.value}s, sleeping...", flush=True)
        await asyncio.sleep(e.value + 1)
        await safe_delete(chat)
    except RPCError as e:
        print(f"\n❌ RPCError at {chat.id}: {e}", flush=True)

async def main():
    deleted = []

    async with app:
        dialogs = [dialog async for dialog in app.get_dialogs()]
        total = len(dialogs)
        print(f"🚀 Total {total} dialogs to check.\n")

        for dialog in tqdm(dialogs, ncols=80, desc="Deleting Personal Chats"):
            chat = dialog.chat

            if chat.type == ChatType.PRIVATE and not getattr(chat, "is_deleted", False):
                deleted.append({
                    "id": chat.id,
                    "title": chat.title or chat.first_name or "",
                    "username": chat.username or "",
                })

                await safe_delete(chat)

            await asyncio.sleep(0.05)  # halka pause to avoid flood

    with open("deleted_personal_chats.json", "w", encoding="utf-8") as f:
        json.dump(deleted, f, indent=2, ensure_ascii=False)

    print(f"\n🎉 Deleted {len(deleted)} personal chats successfully!")

if __name__ == "__main__":
    app.run(main())
