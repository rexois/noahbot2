import aiosqlite
import logging
from datetime import datetime

DB_PATH = "bot.db"
logger = logging.getLogger(__name__)


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id     INTEGER PRIMARY KEY,
                username    TEXT,
                full_name   TEXT,
                balance     INTEGER DEFAULT 0,
                referral_code TEXT UNIQUE,
                referred_by INTEGER DEFAULT NULL,
                join_date   TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS subscriptions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER,
                account_code TEXT,
                plan_name   TEXT,
                expire_date TEXT,
                activated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(user_id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER,
                amount      INTEGER,
                type        TEXT,
                status      TEXT DEFAULT 'pending',
                crypto_type TEXT,
                tx_hash     TEXT,
                created_at  TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(user_id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS account_codes (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                code        TEXT UNIQUE,
                plan_name   TEXT,
                duration_days INTEGER,
                price       INTEGER,
                is_used     INTEGER DEFAULT 0,
                used_by     INTEGER DEFAULT NULL,
                added_at    TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS plans (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT UNIQUE,
                duration_days INTEGER,
                price       INTEGER,
                description TEXT
            )
        """)
        # ── جدول تنظیمات دینامیک (همه چیز از اینجا کنترل میشه) ─────────
        await db.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key     TEXT PRIMARY KEY,
                value   TEXT
            )
        """)
        defaults = [
            ("support_username",   "@your_support"),
            ("channel_id",         "@your_channel"),
            ("channel_link",       "https://t.me/your_channel"),
            ("referral_bonus",     "5000"),
            # ── کیف‌پول‌های کریپتو ─────────────────────────────────────────
            ("wallet_usdt_trc20",  "YOUR_USDT_TRC20_ADDRESS"),
            ("wallet_trx",         "YOUR_TRX_ADDRESS"),
            ("wallet_ton",         "YOUR_TON_ADDRESS"),
            # ── قیمت‌های دستی (خالی = از Wallex بگیر) ──────────────────────
            ("usdt_price_manual",  ""),
            ("trx_price_manual",   ""),
            ("ton_price_manual",   ""),
            ("use_manual_prices",  "0"),
            # ── PuzzleBot ───────────────────────────────────────────────────
            ("puzzlebot_api_key",  "YOUR_PUZZLEBOT_API_KEY"),
            ("puzzlebot_secret",   ""),
        ]
        for key, val in defaults:
            await db.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?,?)", (key, val)
            )
        await db.commit()
    logger.info("Database initialized.")


# ─── SETTINGS ─────────────────────────────────────────────────────────────────

async def get_setting(key: str) -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT value FROM settings WHERE key=?", (key,)) as cur:
            row = await cur.fetchone()
            return row[0] if row else ""


async def set_setting(key: str, value: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, value)
        )
        await db.commit()


async def get_all_settings() -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT key, value FROM settings") as cur:
            rows = await cur.fetchall()
            return {r[0]: r[1] for r in rows}


# ─── USER ─────────────────────────────────────────────────────────────────────

async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)) as cur:
            return await cur.fetchone()


async def create_user(user_id: int, username: str, full_name: str, referred_by: int = None):
    import random, string
    ref_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, username, full_name, referral_code, referred_by) VALUES (?,?,?,?,?)",
            (user_id, username, full_name, ref_code, referred_by)
        )
        await db.commit()


async def get_user_by_referral(code: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE referral_code=?", (code,)) as cur:
            return await cur.fetchone()


async def add_balance(user_id: int, amount: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (amount, user_id))
        await db.commit()


async def deduct_balance(user_id: int, amount: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT balance FROM users WHERE user_id=?", (user_id,)) as cur:
            row = await cur.fetchone()
        if not row or row[0] < amount:
            return False
        await db.execute("UPDATE users SET balance=balance-? WHERE user_id=?", (amount, user_id))
        await db.commit()
        return True


async def get_all_users():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users") as cur:
            return await cur.fetchall()


async def get_user_count() -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM users") as cur:
            row = await cur.fetchone()
            return row[0] if row else 0


# ─── TRANSACTIONS ──────────────────────────────────────────────────────────────

async def add_transaction(user_id: int, amount: int, tx_type: str,
                          crypto_type: str = None, tx_hash: str = None):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO transactions (user_id, amount, type, crypto_type, tx_hash) VALUES (?,?,?,?,?)",
            (user_id, amount, tx_type, crypto_type, tx_hash)
        )
        await db.commit()


async def get_pending_transactions():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM transactions WHERE status='pending' ORDER BY created_at DESC"
        ) as cur:
            return await cur.fetchall()


async def get_transaction_by_id(tx_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM transactions WHERE id=?", (tx_id,)) as cur:
            return await cur.fetchone()


async def confirm_transaction(tx_id: int, user_id: int, amount: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE transactions SET status='confirmed' WHERE id=?", (tx_id,))
        await db.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (amount, user_id))
        await db.commit()


async def reject_transaction(tx_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE transactions SET status='rejected' WHERE id=?", (tx_id,))
        await db.commit()


async def get_user_transactions(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM transactions WHERE user_id=? ORDER BY created_at DESC LIMIT 10",
            (user_id,)
        ) as cur:
            return await cur.fetchall()


# ─── ACCOUNT CODES ────────────────────────────────────────────────────────────

async def add_account_code(code: str, plan_name: str, duration_days: int, price: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO account_codes (code, plan_name, duration_days, price) VALUES (?,?,?,?)",
            (code, plan_name, duration_days, price)
        )
        await db.commit()


async def get_available_codes(plan_name: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM account_codes WHERE plan_name=? AND is_used=0", (plan_name,)
        ) as cur:
            return await cur.fetchall()


async def get_code_stats():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT plan_name,
                   COUNT(*) as total,
                   SUM(CASE WHEN is_used=0 THEN 1 ELSE 0 END) as available
            FROM account_codes GROUP BY plan_name
        """) as cur:
            return await cur.fetchall()


async def use_account_code(code_id: int, user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE account_codes SET is_used=1, used_by=? WHERE id=?", (user_id, code_id)
        )
        await db.commit()


async def get_user_subscriptions(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM subscriptions WHERE user_id=? ORDER BY activated_at DESC", (user_id,)
        ) as cur:
            return await cur.fetchall()


async def add_subscription(user_id: int, account_code: str, plan_name: str, duration_days: int):
    from datetime import timedelta
    expire = (datetime.now() + timedelta(days=duration_days)).strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO subscriptions (user_id, account_code, plan_name, expire_date) VALUES (?,?,?,?)",
            (user_id, account_code, plan_name, expire)
        )
        await db.commit()


# ─── PLANS ────────────────────────────────────────────────────────────────────

async def get_plans():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM plans ORDER BY price") as cur:
            return await cur.fetchall()


async def add_plan(name: str, duration_days: int, price: int, description: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO plans (name, duration_days, price, description) VALUES (?,?,?,?)",
            (name, duration_days, price, description)
        )
        await db.commit()


async def delete_plan(name: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM plans WHERE name=?", (name,))
        await db.commit()


# ─── REFERRAL ─────────────────────────────────────────────────────────────────

async def get_referral_count(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM users WHERE referred_by=?", (user_id,)) as cur:
            row = await cur.fetchone()
            return row[0] if row else 0
