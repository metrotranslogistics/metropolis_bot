import json
import os
import asyncio
from pathlib import Path
from datetime import datetime

import httpx
from telegram import Update
from telegram.error import Forbidden, BadRequest, TimedOut, NetworkError
from telegram.request import HTTPXRequest
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters


CLIENTS_FILE = Path("clients.json")
LAST_CARGO_FILE = Path("last_cargo_by_client.json")
OFFERS_FILE = Path("offers_local.jsonl")

SERVICE_URL = "http://127.0.0.1:8000/offers"

BOT_TOKEN = os.environ["BOT_TOKEN"]

SEND_INTERVAL_SECONDS = 60


def load_json_file(path: Path, default):
    if not path.exists():
        return default

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json_file(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def append_jsonl(path: Path, data: dict) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False) + "\n")


def get_test_cargo() -> dict:
    return {
        "cargo_id": 101,
        "from_city": "თბილისი",
        "to_city": "ბათუმი",
        "cargo_type": "საყოფაცხოვრებო ნივთები",
        "weight_kg": 1200,
        "ready_date": datetime.now().strftime("%Y-%m-%d")
    }


def cargo_text(cargo: dict) -> str:
    return (
        "🚚 ახალი ტვირთი ხელმისაწვდომია\n\n"
        f"მარშრუტი: {cargo['from_city']} → {cargo['to_city']}\n"
        f"ტვირთი: {cargo['cargo_type']}\n"
        f"წონა: {cargo['weight_kg']} კგ\n"
        f"მზად არის: {cargo['ready_date']}\n\n"
        "გთხოვთ მოგვწეროთ თქვენი ფასი GEL-ში.\n"
        "მაგალითად: 850"
    )


async def send_offer_to_service(data: dict) -> dict:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(SERVICE_URL, json=data)
        response.raise_for_status()
        return response.json()


async def send_cargo_to_client(bot, chat_id: int, cargo: dict):
    await bot.send_message(chat_id=chat_id, text=cargo_text(cargo))

    last_cargo = load_json_file(LAST_CARGO_FILE, {})
    last_cargo[str(chat_id)] = {
        "cargo_id": cargo["cargo_id"],
        "sent_at": datetime.now().isoformat()
    }
    save_json_file(LAST_CARGO_FILE, last_cargo)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat_id = update.effective_chat.id

    clients = load_json_file(CLIENTS_FILE, {})
    clients[str(chat_id)] = {
        "chat_id": chat_id,
        "full_name": user.full_name,
        "username": user.username,
        "status": "active",
        "started_at": datetime.now().isoformat()
    }
    save_json_file(CLIENTS_FILE, clients)

    await update.message.reply_text(
        "გამარჯობა! თქვენ დარეგისტრირდით Metrotranslogistics-ის ბოტში.\n"
        "ახლავე გამოგიგზავნით ტვირთის სატესტო შეთავაზებას."
    )

    cargo = get_test_cargo()
    await send_cargo_to_client(context.bot, chat_id, cargo)


async def clients_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    clients = load_json_file(CLIENTS_FILE, {})
    await update.message.reply_text(f"დარეგისტრირებული კლიენტები: {len(clients)}")


async def sendnow(update: Update, context: ContextTypes.DEFAULT_TYPE):
    clients = load_json_file(CLIENTS_FILE, {})
    cargo = get_test_cargo()

    sent = 0
    failed = 0

    for chat_id_str, client in clients.items():
        if client.get("status") != "active":
            continue

        chat_id = int(chat_id_str)

        try:
            await send_cargo_to_client(context.bot, chat_id, cargo)
            sent += 1
        except Forbidden:
            client["status"] = "blocked"
            failed += 1
        except Exception as e:
            print(f"Send failed for {chat_id}: {e}")
            failed += 1

    save_json_file(CLIENTS_FILE, clients)

    await update.message.reply_text(
        f"გაგზავნილია: {sent}\nვერ გაიგზავნა: {failed}"
    )


async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    clients = load_json_file(CLIENTS_FILE, {})
    if str(chat_id) in clients:
        clients[str(chat_id)]["status"] = "inactive"
        save_json_file(CLIENTS_FILE, clients)
    await update.message.reply_text("გამოწერა გაუქმებულია. შეტყობინებები აღარ მოგივა.")


async def handle_price_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat_id = update.effective_chat.id
    text = update.message.text.strip()

    try:
        price = float(text.replace(",", "."))
    except ValueError:
        await update.message.reply_text(
            "გთხოვთ მოგვწეროთ მხოლოდ ფასი რიცხვით, მაგალითად: 850"
        )
        return

    last_cargo = load_json_file(LAST_CARGO_FILE, {})
    cargo_info = last_cargo.get(str(chat_id))

    if not cargo_info:
        await update.message.reply_text(
            "ჯერ აქტიური ტვირთი არ გაქვთ მიღებული. დაელოდეთ ახალ შეთავაზებას."
        )
        return

    offer = {
        "cargo_id": cargo_info["cargo_id"],
        "driver_chat_id": chat_id,
        "driver_name": user.full_name,
        "driver_username": user.username,
        "price": price,
        "currency": "GEL",
        "received_at": datetime.now().isoformat()
    }

    append_jsonl(OFFERS_FILE, offer)

    try:
        service_response = await send_offer_to_service(offer)
        print("SERVICE RESPONSE:", service_response)

        await update.message.reply_text(
            "თქვენი ფასი მიღებულია და გადაეცა სისტემას. მადლობა."
        )
    except Exception as e:
        print("SERVICE ERROR:", e)
        await update.message.reply_text(
            "ფასი მივიღეთ და დროებით შევინახეთ, მაგრამ სერვისზე გაგზავნა ვერ მოხერხდა."
        )


async def periodic_sender(app):
    while True:
        await asyncio.sleep(SEND_INTERVAL_SECONDS)

        clients = load_json_file(CLIENTS_FILE, {})
        cargo = get_test_cargo()

        for chat_id_str, client in clients.items():
            if client.get("status") != "active":
                continue

            chat_id = int(chat_id_str)

            try:
                await send_cargo_to_client(app.bot, chat_id, cargo)
                print(f"Cargo sent to {chat_id}")
            except Forbidden:
                print(f"User blocked bot: {chat_id}")
                client["status"] = "blocked"
                save_json_file(CLIENTS_FILE, clients)
            except (TimedOut, NetworkError) as e:
                print(f"Network problem for {chat_id}: {e}")
            except BadRequest as e:
                print(f"Bad request for {chat_id}: {e}")
            except Exception as e:
                print(f"Unknown send error for {chat_id}: {e}")


async def post_init(app):
    asyncio.create_task(periodic_sender(app))


def main():
    request = HTTPXRequest(
        connect_timeout=30,
        read_timeout=60,
        write_timeout=30,
        pool_timeout=30,
    )

    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .request(request)
        .get_updates_request(request)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(CommandHandler("clients", clients_command))
    app.add_handler(CommandHandler("sendnow", sendnow))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_price_answer))

    print("Bot is running...")
    app.run_polling(
        poll_interval=1,
        timeout=30,
        bootstrap_retries=-1
    )


if __name__ == "__main__":
    main()
