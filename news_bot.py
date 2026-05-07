"""
NewX — Daily News Telegram Bot
Main handler for AWS Lambda / Google Cloud Functions / Local execution.

Compiles a real-time news briefing using Gemini AI with Google Search
grounding and delivers it to Telegram.

Usage:
  AWS Lambda:  Handler = news_bot.lambda_handler
  Google CF:   Entry point = gcf_handler
  Local test:  python news_bot.py
"""

import sys
import json
import logging
import time
from datetime import datetime, timezone, timedelta

from config import get_config, validate_config
from news_fetcher import fetch_news
from telegram_sender import send_briefing, send_admin_alert

# ─── Logging Setup ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("NewX")

IST = timezone(timedelta(hours=5, minutes=30))


def run_briefing():
    """
    Core logic: fetch news via Gemini, send via Telegram.
    Includes full retry with exponential backoff.

    Returns:
        dict: Result with status and details.
    """
    start_time = time.time()
    now_ist = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")
    logger.info(f"═══ NewX Daily Briefing — Started at {now_ist} ═══")

    # Load and validate config
    try:
        config = get_config()
        validate_config(config)
    except ValueError as e:
        logger.critical(f"Configuration error: {e}")
        return {"status": "ERROR", "error": str(e)}

    retry_intervals = config["RETRY_INTERVALS_SEC"]  # [60, 300, 900]
    last_error = ""

    # Main retry loop (for the entire fetch+send pipeline)
    for attempt in range(1, config["MAX_RETRIES"] + 1):
        logger.info(f"── Pipeline attempt {attempt}/{config['MAX_RETRIES']} ──")

        # Step 1: Fetch news from Gemini
        logger.info("Step 1: Fetching news via Gemini API...")
        briefing = fetch_news(config)

        if not briefing:
            last_error = "Gemini API failed to generate briefing"
            logger.error(last_error)
            if attempt < config["MAX_RETRIES"]:
                wait = retry_intervals[attempt - 1]
                logger.info(f"Waiting {wait}s before retry...")
                time.sleep(wait)
            continue

        logger.info(f"Step 1 complete: {len(briefing)} characters generated.")

        # Step 2: Send to Telegram
        logger.info("Step 2: Sending briefing to Telegram...")
        success = send_briefing(briefing, config)

        if success:
            elapsed = round(time.time() - start_time, 1)
            logger.info(
                f"═══ NewX Briefing delivered successfully! "
                f"({elapsed}s total) ═══"
            )
            return {
                "status": "SUCCESS",
                "timestamp": now_ist,
                "chars": len(briefing),
                "elapsed_seconds": elapsed,
            }
        else:
            last_error = "Telegram delivery partially or fully failed"
            logger.error(last_error)
            if attempt < config["MAX_RETRIES"]:
                wait = retry_intervals[attempt - 1]
                logger.info(f"Waiting {wait}s before retry...")
                time.sleep(wait)

    # All retries exhausted — alert admin
    logger.critical(f"All {config['MAX_RETRIES']} attempts failed: {last_error}")
    try:
        send_admin_alert(
            f"❌ Daily briefing FAILED after {config['MAX_RETRIES']} attempts.\n"
            f"Last error: {last_error}\n"
            f"Time: {now_ist}",
            config,
        )
    except Exception as e:
        logger.error(f"Could not send admin alert: {e}")

    return {"status": "FAILED", "error": last_error, "timestamp": now_ist}


# ─── AWS Lambda Handler ────────────────────────────────────────
def lambda_handler(event, context):
    """AWS Lambda entry point. Triggered by EventBridge/CloudWatch cron."""
    logger.info(f"Lambda invoked. Event: {json.dumps(event)[:200]}")
    result = run_briefing()
    return {
        "statusCode": 200 if result["status"] == "SUCCESS" else 500,
        "body": json.dumps(result),
    }


# ─── Google Cloud Function Handler ─────────────────────────────
def gcf_handler(request):
    """Google Cloud Function entry point. Triggered by Cloud Scheduler."""
    logger.info("GCF invoked.")
    result = run_briefing()
    return (json.dumps(result), 200 if result["status"] == "SUCCESS" else 500)


# ─── Local Execution ───────────────────────────────────────────
if __name__ == "__main__":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    print("\n>>> NewX Bot - Manual trigger\n")
    result = run_briefing()
    print(f"\nResult: {json.dumps(result, indent=2)}")
    sys.exit(0 if result["status"] == "SUCCESS" else 1)
