"""
Configuration loader for NewX Telegram News Bot.
Loads secrets from environment variables (Lambda/GCF) or .env (local).
"""

import os
import logging

# Try loading .env for local development; skip silently in Lambda/GCF
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logger = logging.getLogger(__name__)


def get_config():
    """Load and return bot configuration dictionary."""
    config = {
        # --- Required Secrets ---
        "TELEGRAM_BOT_TOKEN": os.environ.get("TELEGRAM_BOT_TOKEN", ""),
        "TELEGRAM_CHAT_ID": os.environ.get("TELEGRAM_CHAT_ID", ""),
        "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", ""),

        # --- Optional ---
        "ADMIN_CHAT_ID": os.environ.get(
            "ADMIN_CHAT_ID", os.environ.get("TELEGRAM_CHAT_ID", "")
        ),

        # --- Bot Settings ---
        "BOT_NAME": "NewX",
        "GEMINI_MODEL": os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite"),
        "MAX_RETRIES": 3,
        "RETRY_INTERVALS_SEC": [60, 300, 900],  # 1 min, 5 min, 15 min
        "TELEGRAM_MAX_LENGTH": 4000,  # safe margin under 4096
    }
    return config


def validate_config(config):
    """Validate that all required secrets are present."""
    required = ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "GEMINI_API_KEY"]
    missing = [k for k in required if not config.get(k)]
    if missing:
        raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
    logger.info("Configuration validated successfully.")
    return True
