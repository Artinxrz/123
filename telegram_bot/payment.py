# payment.py
from flask import Flask, request, jsonify
import requests
import json

import config
from database import activate_subscription, get_user_status

# A simple queue to pass messages from Flask to the Telegram bot
# In a production environment, you might want to use a more robust solution like Redis or RabbitMQ
from queue import Queue
notification_queue = Queue()

app = Flask(__name__)

# Zarinpal API URLs
ZARINPAL_API_REQUEST = "https://api.zarinpal.com/pg/v4/payment/request.json"
ZARINPAL_API_VERIFY = "https://api.zarinpal.com/pg/v4/payment/verify.json"
ZARINPAL_API_STARTPAY = "https://www.zarinpal.com/pg/StartPay/"

def create_payment_link(amount: int, user_id: int, email: str) -> str:
    """
    Creates a real payment link using Zarinpal API.
    Returns the URL for the user to complete the payment.
    """
    callback_url = f"{config.WEBHOOK_URL}/verify/{user_id}"

    payload = {
        "merchant_id": config.ZARINPAL_MERCHANT_ID,
        "amount": amount * 10,  # Convert Toman to Rial
        "callback_url": callback_url,
        "description": f"خرید اشتراک ChatGPT - UserID: {user_id}",
        "metadata": {"email": email, "user_id": str(user_id)}
    }
    headers = {"Content-Type": "application/json", "Accept": "application/json"}

    try:
        response = requests.post(ZARINPAL_API_REQUEST, data=json.dumps(payload), headers=headers, timeout=10)
        response.raise_for_status()
        result = response.json()

        if result.get("data") and result["data"].get("code") == 100:
            authority = result["data"]["authority"]
            return f"{ZARINPAL_API_STARTPAY}{authority}"
        else:
            error_message = result.get("errors", {}).get("message", "خطای نامشخص از درگاه پرداخت")
            print(f"Zarinpal request error: {error_message}")
            return None
    except requests.exceptions.RequestException as e:
        print(f"Error connecting to Zarinpal: {e}")
        return None

@app.route("/webhook/verify/<int:user_id>", methods=["GET"])
def verify_payment(user_id: int):
    """
    This webhook is called by Zarinpal after a payment attempt.
    It verifies the payment and puts a notification in the queue for the bot.
    """
    status = request.args.get('Status')
    authority = request.args.get('Authority')

    if not status or not authority:
        return jsonify({"status": "error", "message": "اطلاعات بازگشتی از درگاه ناقص است."}), 400

    if status == 'OK':
        # --- Verify the payment with Zarinpal ---
        user_data = get_user_status(user_id)
        if not user_data:
             return jsonify({"status": "error", "message": "کاربر یافت نشد."}), 404

        # This is a placeholder for the actual amount.
        # In a real app, you should retrieve the amount from your DB based on the transaction.
        amount = 150000

        payload = {
            "merchant_id": config.ZARINPAL_MERCHANT_ID,
            "amount": amount * 10,
            "authority": authority
        }
        headers = {"Content-Type": "application/json", "Accept": "application/json"}

        try:
            response = requests.post(ZARINPAL_API_VERIFY, data=json.dumps(payload), headers=headers, timeout=10)
            response.raise_for_status()
            result = response.json()

            if result.get("data") and result["data"].get("code") == 100:
                # Payment is successful
                activate_subscription(user_id)
                ref_id = result["data"].get("ref_id", "N/A")

                # Queue a success message for the bot to send
                message = (
                    f"پرداخت شما با موفقیت انجام شد! ✅\n"
                    f"اشتراک شما فعال شد.\n"
                    f"کد رهگیری: `{ref_id}`"
                )
                notification_queue.put({'user_id': user_id, 'message': message, 'status': 'success'})

                # You can redirect the user to your bot
                return f"پرداخت موفق بود! لطفاً به ربات تلگرام بازگردید."

            else:
                error_message = result.get("errors", {}).get("message", "تایید پرداخت ناموفق بود")
                notification_queue.put({'user_id': user_id, 'message': f"پرداخت شما ناموفق بود. ❌\nعلت: {error_message}", 'status': 'failure'})
                return "تایید پرداخت ناموفق بود."

        except requests.exceptions.RequestException as e:
            print(f"Error verifying payment with Zarinpal: {e}")
            return "خطا در ارتباط با سرور درگاه پرداخت.", 500
    else:
        # Payment was not successful
        notification_queue.put({'user_id': user_id, 'message': "پرداخت توسط شما لغو شد.", 'status': 'cancelled'})
        return "پرداخت ناموفق بود یا توسط شما لغو شد."
