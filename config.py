import os

# ─── تلگرام ───────────────────────────────────────────────────────────────────
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

# آیدی عددی ادمین‌ها (میتونی چند تا بذاری با کاما)
_admin_ids_raw = os.getenv("ADMIN_IDS", "123456789")
ADMIN_IDS = [int(x.strip()) for x in _admin_ids_raw.split(",") if x.strip().isdigit()]

# ─── Railway ──────────────────────────────────────────────────────────────────
# Railway خودش PORT رو ست میکنه — نباید دستی تغییر بدی
PORT = int(os.getenv("PORT", 8080))

# ─── Nobitex ──────────────────────────────────────────────────────────────────
NOBITEX_API_URL = "https://api.nobitex.ir/market/stats"
