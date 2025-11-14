# main.py
import asyncio
from telegram.ext import Application
import threading
import time

import config
from bot_logic import setup_handlers
from payment import app as flask_app, notification_queue
from database import initialize_database, get_user_status
from openai_utils import send_workspace_invitation

def run_flask_app():
    """Runs the Flask web server in a separate thread."""
    flask_app.run(port=config.FLASK_PORT, host="0.0.0.0", use_reloader=False)

async def check_payment_notifications(application: Application):
    """Periodically checks the queue for payment notifications and sends them to users."""
    print("Notification checker started...")
    while True:
        if not notification_queue.empty():
            notification = notification_queue.get()
            user_id = notification['user_id']
            message = notification['message']
            status = notification['status']

            try:
                await application.bot.send_message(
                    chat_id=user_id,
                    text=message,
                    parse_mode='Markdown'
                )
                print(f"Sent payment notification to user {user_id}.")

                # If payment was successful, trigger the OpenAI invitation process
                if status == 'success':
                    print(f"Triggering OpenAI invitation for user {user_id}...")
                    user_data = get_user_status(user_id)
                    if user_data and user_data['email']:
                        email = user_data['email']
                        success, message = send_workspace_invitation(email)

                        invitation_message = ""
                        if success:
                            invitation_message = f" دعوت‌نامه عضویت در Workspace به ایمیل {email} ارسال شد. لطفاً صندوق ورودی (و اسپم) خود را بررسی کنید."
                        else:
                            invitation_message = f"خطا در ارسال دعوت‌نامه به ایمیل {email}. لطفاً با پشتیبانی تماس بگیرید."

                        await application.bot.send_message(chat_id=user_id, text=invitation_message)
                    else:
                        print(f"Could not find email for user {user_id} to send invitation.")

            except Exception as e:
                print(f"Failed to send message to user {user_id}: {e}")

        await asyncio.sleep(1) # Check every second

async def main() -> None:
    """Starts the Telegram bot and the notification checker."""
    application = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()

    setup_handlers(application)

    # Start the notification checker as a background task
    asyncio.create_task(check_payment_notifications(application))

    print("Telegram Bot is running...")
    await application.run_polling()


if __name__ == "__main__":
    initialize_database()

    flask_thread = threading.Thread(target=run_flask_app)
    flask_thread.daemon = True
    flask_thread.start()
    print(f"Flask server is running on port {config.FLASK_PORT}...")

    asyncio.run(main())
