# database.py
import sqlite3
from datetime import datetime, timedelta

DB_NAME = "bot_database.db"

def get_db_connection():
    """Establishes a connection to the database."""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row  # This allows accessing columns by name
    return conn

def initialize_database():
    """Creates the necessary tables in the database if they don't exist."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Create users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        telegram_id INTEGER PRIMARY KEY,
        email TEXT,
        subscription_status TEXT DEFAULT 'none', -- Can be: none, pending, active, expired
        expiration_date TIMESTAMP,
        join_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()
    print("Database initialized successfully.")

# --- User Management Functions ---

def add_or_get_user(telegram_id: int):
    """
    Adds a new user to the database if they don't exist, or retrieves existing user info.
    Returns user data.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,))
    user = cursor.fetchone()

    if not user:
        cursor.execute(
            "INSERT INTO users (telegram_id, subscription_status) VALUES (?, 'none')",
            (telegram_id,)
        )
        conn.commit()
        cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,))
        user = cursor.fetchone()

    conn.close()
    return user

def set_user_email(telegram_id: int, email: str):
    """Sets or updates a user's email and marks their status as pending payment."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "UPDATE users SET email = ?, subscription_status = 'pending' WHERE telegram_id = ?",
        (email, telegram_id)
    )

    conn.commit()
    conn.close()

def activate_subscription(telegram_id: int, duration_days: int = 30):
    """Activates a user's subscription for a given duration."""
    conn = get_db_connection()
    cursor = conn.cursor()

    expiration_date = datetime.now() + timedelta(days=duration_days)

    cursor.execute(
        "UPDATE users SET subscription_status = 'active', expiration_date = ? WHERE telegram_id = ?",
        (expiration_date, telegram_id)
    )

    conn.commit()
    conn.close()
    print(f"Subscription activated for user {telegram_id}. Expires on {expiration_date.strftime('%Y-%m-%d')}")

def get_user_status(telegram_id: int):
    """Retrieves the full status and info of a user."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,))
    user = cursor.fetchone()

    conn.close()

    if user and user['subscription_status'] == 'active':
        # Check if the subscription has expired
        if datetime.now() > datetime.fromisoformat(user['expiration_date']):
            # Subscription has expired, update the database
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET subscription_status = 'expired' WHERE telegram_id = ?", (telegram_id,))
            conn.commit()
            conn.close()
            # Fetch the updated user data
            return get_user_status(telegram_id)

    return user

def get_all_users():
    """Retrieves a list of all users from the database."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT telegram_id, email, subscription_status, expiration_date FROM users ORDER BY join_date DESC")
    users = cursor.fetchall()
    conn.close()
    return users
