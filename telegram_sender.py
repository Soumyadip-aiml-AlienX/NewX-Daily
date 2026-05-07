"""
Telegram message sender for NewX Bot.
Handles message splitting (4096 char limit) and delivery with retry logic.
"""

import time
import logging
import requests

logger = logging.getLogger(__name__)

TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/sendMessage"

# Section separators used to split the briefing into Telegram-safe chunks
SECTION_MARKERS = [
    "\n🇮🇳 INDIA NEWS",
    "\n🔬 GLOBAL SCIENCE & TECHNOLOGY",
    "\n🇮🇳 INDIA SCIENCE & TECHNOLOGY",
    "\n📊 MARKET & ECONOMY SNAPSHOT",
]


def _split_message(text, max_length=4000):
    """
    Split a long message into chunks that fit within Telegram's limit.
    Splits at section boundaries (━━━ lines before major headers).

    Args:
        text: Full briefing text.
        max_length: Maximum characters per message (default 4000, safe under 4096).

    Returns:
        list[str]: List of message chunks.
    """
    # Try splitting at major section markers
    chunks = []
    remaining = text

    for marker in SECTION_MARKERS:
        if marker in remaining:
            idx = remaining.index(marker)
            # Look backwards for the ━━━ separator line before this section
            separator_search = remaining[:idx].rfind("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            if separator_search > 0:
                split_point = separator_search
            else:
                split_point = idx

            chunk = remaining[:split_point].strip()
            if chunk:
                chunks.append(chunk)
            remaining = remaining[split_point:].strip()

    # Add whatever remains
    if remaining.strip():
        chunks.append(remaining.strip())

    # If any chunk is still too long, force-split at line boundaries
    final_chunks = []
    for chunk in chunks:
        if len(chunk) <= max_length:
            final_chunks.append(chunk)
        else:
            final_chunks.extend(_force_split(chunk, max_length))

    return final_chunks if final_chunks else [text[:max_length]]


def _force_split(text, max_length):
    """Force-split a chunk at line boundaries if it exceeds max_length."""
    lines = text.split("\n")
    parts = []
    current = ""

    for line in lines:
        if len(current) + len(line) + 1 > max_length:
            if current:
                parts.append(current.strip())
            current = line
        else:
            current += "\n" + line if current else line

    if current.strip():
        parts.append(current.strip())

    return parts


def send_briefing(briefing_text, config):
    """
    Send the news briefing to Telegram, split across multiple messages.

    Args:
        briefing_text: The full news briefing string.
        config: Bot configuration dictionary.

    Returns:
        bool: True if all messages sent successfully.
    """
    token = config["TELEGRAM_BOT_TOKEN"]
    chat_id = config["TELEGRAM_CHAT_ID"]
    max_len = config.get("TELEGRAM_MAX_LENGTH", 4000)

    chunks = _split_message(briefing_text, max_len)
    logger.info(f"Briefing split into {len(chunks)} message(s).")

    all_sent = True
    for i, chunk in enumerate(chunks, 1):
        success = _send_single_message(token, chat_id, chunk, i, len(chunks))
        if not success:
            all_sent = False
        # 1.5s delay between messages to respect Telegram rate limits
        if i < len(chunks):
            time.sleep(1.5)

    return all_sent


def _send_single_message(token, chat_id, text, part_num, total_parts):
    """
    Send a single message to Telegram with retry logic.

    Args:
        token: Telegram bot token.
        chat_id: Target chat ID.
        text: Message text.
        part_num: Current part number.
        total_parts: Total number of parts.

    Returns:
        bool: True if sent successfully.
    """
    url = TELEGRAM_API_URL.format(token=token)
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }

    retry_intervals = [5, 15, 30]  # seconds (shorter retries for individual messages)

    for attempt in range(1, 4):
        try:
            logger.info(
                f"Sending message part {part_num}/{total_parts} "
                f"({len(text)} chars, attempt {attempt})..."
            )
            response = requests.post(url, json=payload, timeout=30)

            if response.status_code == 200:
                logger.info(f"Part {part_num}/{total_parts} sent successfully.")
                return True

            # Handle Telegram rate limiting (429)
            if response.status_code == 429:
                retry_after = response.json().get("parameters", {}).get(
                    "retry_after", retry_intervals[attempt - 1]
                )
                logger.warning(f"Rate limited. Waiting {retry_after}s...")
                time.sleep(retry_after)
                continue

            logger.error(
                f"Telegram API error {response.status_code}: "
                f"{response.text[:300]}"
            )

        except requests.exceptions.Timeout:
            logger.warning(f"Telegram send timeout on attempt {attempt}")
        except Exception as e:
            logger.error(f"Telegram send error: {e}")

        # Wait before retry
        if attempt < 3:
            wait = retry_intervals[attempt - 1]
            logger.info(f"Retrying in {wait}s...")
            time.sleep(wait)

    logger.error(f"Failed to send part {part_num}/{total_parts} after 3 attempts.")
    return False


def send_admin_alert(message, config):
    """Send an error alert to the admin chat."""
    token = config["TELEGRAM_BOT_TOKEN"]
    admin_id = config.get("ADMIN_CHAT_ID", config["TELEGRAM_CHAT_ID"])

    alert_text = f"⚠️ NewX Bot Alert\n━━━━━━━━━━━━\n{message}"

    url = TELEGRAM_API_URL.format(token=token)
    payload = {
        "chat_id": admin_id,
        "text": alert_text,
        "disable_web_page_preview": True,
    }

    try:
        requests.post(url, json=payload, timeout=15)
        logger.info("Admin alert sent.")
    except Exception as e:
        logger.error(f"Failed to send admin alert: {e}")
