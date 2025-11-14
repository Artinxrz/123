# config.py

# --- Telegram Bot Configuration ---
TELEGRAM_BOT_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN"  # توکن ربات تلگرام خود را اینجا وارد کنید

# --- Payment Gateway Configuration (Zarinpal Example) ---
ZARINPAL_MERCHANT_ID = "YOUR_ZARINPAL_MERCHANT_ID"  # کد درگاه پرداخت زرین‌پال

# --- OpenAI Configuration ---
OPENAI_API_KEY = "YOUR_OPENAI_API_KEY"  # کلید API OpenAI
OPENAI_ORG_ID = "YOUR_OPENAI_ORG_ID" # شناسه سازمان شما در OpenAI (برای دعوت به Workspace)

# --- Admin Configuration ---
ADMIN_TELEGRAM_ID = 123456789  # شناسه کاربری تلگرام ادمین ربات

# --- Webhook Configuration (برای درگاه پرداخت) ---
WEBHOOK_URL = "https://your-domain.com/webhook" # آدرس دامنه شما برای دریافت پاسخ درگاه
FLASK_PORT = 5000 # پورتی که Flask روی آن اجرا می‌شود
