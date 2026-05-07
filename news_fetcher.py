"""
News Fetcher for NewX Bot.
Fetches headlines from free RSS feeds and uses Google Gemini API
(without Search Grounding) to format a structured daily news briefing.
"""

import logging
import requests
import feedparser
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))

GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "{model}:generateContent?key={api_key}"
)

# RSS Feeds to aggregate
RSS_FEEDS = {
    "World": [
        "http://feeds.bbci.co.uk/news/world/rss.xml",
        "https://www.aljazeera.com/xml/rss/all.xml",
    ],
    "India": [
        "https://timesofindia.indiatimes.com/rssfeedstopstories.cms",
        "https://www.thehindu.com/news/national/feeder/default.rss",
        "https://feeds.feedburner.com/ndtvnews-india-news",
    ],
    "Tech & Science": [
        "https://techcrunch.com/feed/",
        "https://www.wired.com/feed/rss",
        "https://www.nasa.gov/rss/dyn/breaking_news.rss",
    ],
    "Markets": [
        "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    ]
}

def _fetch_rss_headlines():
    """Download and aggregate top headlines from all RSS feeds."""
    raw_news = []
    
    for category, feeds in RSS_FEEDS.items():
        raw_news.append(f"\n--- {category.upper()} HEADLINES ---")
        for url in feeds:
            try:
                logger.info(f"Fetching RSS: {url}")
                feed = feedparser.parse(url)
                # Take top 10 items per feed
                for entry in feed.entries[:10]:
                    title = entry.get("title", "")
                    # Clean up description (some RSS feeds have HTML)
                    summary = entry.get("summary", "").split("<")[0]
                    raw_news.append(f"- {title}: {summary}")
            except Exception as e:
                logger.error(f"Error fetching {url}: {e}")
                
    return "\n".join(raw_news)


def _build_news_prompt(raw_news_text):
    """Build the prompt instructing Gemini to format the RSS data."""
    now = datetime.now(IST)
    today_str = now.strftime("%A, %B %d, %Y")
    time_str = now.strftime("%I:%M %p")

    return f"""You are a world-class news curator. Today is {today_str}, {time_str} IST.
Below is a raw, unorganized list of today's news headlines from various global and Indian RSS feeds.

YOUR TASK:
Read the raw headlines provided and compile them into a comprehensive, beautifully structured morning news briefing.

OUTPUT FORMAT — Follow EXACTLY. You may ONLY use <b> and </b> HTML tags for bolding text. NO Markdown (**).

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🌅 <b>GOOD MORNING! Your Complete Daily Briefing</b>
📅 {today_str} | 🕖 7:00 AM IST
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🌍 <b>WORLD NEWS</b>
━━━━━━━━━━━━
[7 stories selected from the World headlines. Each story MUST follow this EXACT format:]

🔹 <b>[HEADLINE IN CAPS]</b>
   📍 [Country/Region] — [2-3 sentence factual summary. Who, what, why it matters.]

[blank line between stories]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🇮🇳 <b>INDIA NEWS</b>
━━━━━━━━━━━━
[7 stories selected from the India headlines. MUST follow this EXACT format:]

🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence factual summary.]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🔬 <b>GLOBAL SCIENCE & TECHNOLOGY</b>
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[6 sub-sections, one story each selected from Tech/Science headlines:]

🤖 <b>AI & MACHINE LEARNING</b>
🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence summary]

🚀 <b>SPACE & ASTRONOMY</b>
🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence summary]

💻 <b>BIG TECH & SOFTWARE</b>
🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence summary]

🧬 <b>SCIENCE & MEDICAL BREAKTHROUGHS</b>
🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence summary]

⚡ <b>ENERGY, EVs & CLIMATE TECH</b>
🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence summary]

🔒 <b>CYBERSECURITY & PRIVACY</b>
🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence summary]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🇮🇳 <b>INDIA SCIENCE & TECHNOLOGY</b>
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[5 sub-sections, one story each, derived from the India/Tech feeds:]

🛸 <b>ISRO & SPACE</b>
🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence summary]

🧪 <b>RESEARCH & BREAKTHROUGHS</b>
🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence summary]

💡 <b>STARTUPS & INDIAN TECH</b>
🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence summary]

📱 <b>DIGITAL INDIA & POLICY</b>
🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence summary]

🎓 <b>ACADEMIA & INNOVATION</b>
🔹 <b>[HEADLINE IN CAPS]</b>
   [2-3 sentence summary]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📊 <b>MARKET TRENDS</b>
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[Summarize the major market trends based on the Markets RSS headlines. MUST follow this EXACT format for each point:]

📈 <b>[TREND HEADLINE IN CAPS]</b>
   [2-3 sentence summary of the trend. Do not use specific ticker numbers unless they are in the text.]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🔥 <b>TODAY'S BIG TREND</b>
━━━━━━━━━━━━━━━━━━━━
[Identify ONE dominant theme across today's news.]
   [3-4 sentences on what it means and what to watch.]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🧠 <b>DID YOU KNOW?</b>
[One fun/fascinating fact tied to today's news. 1-2 sentences.]

💬 <b>QUOTE OF THE DAY</b>
"<i>[Relevant quote]</i>"
— [Name, Title]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📚 Sources: Reuters | BBC | Al Jazeera | The Hindu | NDTV | Times of India | TechCrunch | Wired
🔔 Stay Informed. Stay Ahead. Good Morning! ☀️
          NewX Daily | Powered by Antigravity
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

STRICT RULES:
- ONLY use the news provided in the raw text below.
- Output PLAIN TEXT with basic HTML ONLY. The ONLY HTML tags allowed are <b>, </b>, <i>, and </i>.
- ABSOLUTELY NO markdown (** or _ or #). Do not use asterisks for bullet points.
- The headline MUST be on its own line, preceded by an emoji (like 🔹 or 📈), and wrapped in <b> tags.
- The summary MUST be on the next line, indented with spaces.
- Keep total output under 5500 characters.

RAW HEADLINES:
{raw_news_text}
"""


def fetch_news(config):
    """
    Fetch RSS feeds and call Gemini API to format them.
    NO Search Grounding tool is used to avoid free tier quota limits.
    """
    api_key = config["GEMINI_API_KEY"]
    model = config["GEMINI_MODEL"]
    url = GEMINI_API_URL.format(model=model, api_key=api_key)

    logger.info("Downloading raw RSS headlines...")
    raw_rss_text = _fetch_rss_headlines()
    
    if not raw_rss_text.strip():
        logger.error("Failed to download any RSS feeds.")
        return None

    prompt = _build_news_prompt(raw_rss_text)

    # Note: "tools" array is REMOVED to bypass Search Grounding restriction
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}]
            }
        ],
        "generationConfig": {
            "temperature": 0.5,
            "maxOutputTokens": 8192,
        }
    }

    headers = {"Content-Type": "application/json"}

    for attempt in range(1, 4):
        try:
            logger.info(f"Gemini API formatting call attempt {attempt}/3...")
            response = requests.post(url, json=payload, headers=headers, timeout=60)
            response.raise_for_status()

            data = response.json()
            candidates = data.get("candidates", [])
            if not candidates:
                logger.error(f"Gemini returned no candidates: {data}")
                continue

            parts = candidates[0].get("content", {}).get("parts", [])
            text_parts = [p["text"] for p in parts if "text" in p]

            if not text_parts:
                logger.error("Gemini response contained no text parts.")
                continue

            briefing = "\n".join(text_parts).strip()

            if "WORLD NEWS" not in briefing or "INDIA NEWS" not in briefing:
                logger.warning("Briefing missing expected sections, retrying...")
                continue

            logger.info(f"News briefing formatted successfully ({len(briefing)} chars)")
            return briefing

        except requests.exceptions.Timeout:
            logger.warning(f"Gemini API timeout on attempt {attempt}")
        except requests.exceptions.HTTPError as e:
            logger.error(f"Gemini API HTTP error: {e} — {e.response.text[:500]}")
        except Exception as e:
            logger.error(f"Gemini API unexpected error: {e}")

    logger.error("All 3 Gemini API attempts failed.")
    return None
