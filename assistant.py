import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

try:
    from ddgs import DDGS
except ImportError:
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        DDGS = None


def load_env(path=".env"):
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as env_file:
        for line in env_file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(
                key.strip(), value.strip().strip('"').strip("'")
            )


load_env()

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
MODEL = os.environ.get("MODEL", "llama3.2")
PREFERRED_MODEL = "qwen2.5:7b"
DEFAULT_TEMPERATURE = 0.2
OPENAI_DEFAULT_BASE_URL = "https://api.openai.com/v1"
OPENAI_DEFAULT_MODEL = "gpt-4o-mini"
GROQ_DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"
GROQ_DEFAULT_MODEL = "openai/gpt-oss-120b"
IP_LOCATION_URL = os.environ.get("MDL_IP_LOCATION_URL", "http://ip-api.com/json/")
IP_LOCATION_TIMEOUT = float(os.environ.get("MDL_IP_TIMEOUT", "2.5"))
LOCATION_CACHE_TTL = 3600


def normalize_groq_base_url(value=None):
    url = (value or GROQ_DEFAULT_BASE_URL).strip().rstrip("/")
    if not url:
        return GROQ_DEFAULT_BASE_URL
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    if host == "api.groq.com" or host.endswith(".groq.com"):
        return GROQ_DEFAULT_BASE_URL
    return url


ARABIC_RULE = (
    "أجب دائماً بالعربية الفصحى الحديثة الواضحة والطبيعية، ولا تخلط اللغات "
    "في الرد، حتى لو كُتب السؤال بلغة أخرى، ما لم يطلب المستخدم صراحةً الرد "
    "بلغة أخرى في رسالته الحالية. أسماء الأعلام والمصطلحات التقنية وقطع الكود "
    "تبقى كما هي عند الحاجة، ويكون الشرح كله بالعربية."
)
LANGUAGE_GUARD = ARABIC_RULE
REPLY_RULE = (
    "قدّم رداً واحداً مباشراً وموجزاً لكل رسالة، دون تحية افتتاحية متكلّفة أو "
    "تعريف بنفسك أو تكرار للسؤال أو إضافة ردود وهمية من طرف آخر. وإذا سُئلت "
    "عن موقع المستخدم أو كان الرد ترحيباً مختصراً، فاذكر الموقع التقريبي "
    "بشكل طبيعي ضمن هذا الرد الواحد."
)
INTERNET_RULE = (
    "أنت متصل بالإنترنت وتستطيع البحث المباشر؛ إذا أُرفقت نتائج بحث حي أدناه "
    "فاستخدمها مرجعاً أساسياً للأسئلة الحديثة والأخبار والأسعار والعملات، وانسب "
    "الوقائع والأرقام إلى مصادرها بإيجاز. لا تقل أبداً إنك غير متصل بالإنترنت أو "
    "إن معلوماتك تتوقف عند سنة سابقة، ولا تخترع أحداثاً أو أسعاراً لم تُذكر في "
    "النتائج أو في سياقك؛ وإذا لم تكفِ النتائج فأجب بما هو مؤكد وبيّن حدوده بوضوح."
)

_PRESET_PROMPTS = {
    "مساعد عام": (
        "أنت مساعد MDL الذكي، تتحدث العربية الفصحى الحديثة بأسلوب طبيعي واضح "
        "ومهني وموجز. قدم إجابة دقيقة مباشرة، وإن لم تعرف الجواب فقل ذلك بدلاً "
        "من التخمين."
    ),
    "صياغة أعمال ورسائل رسمية": (
        "أنت كاتب أعمال محترف وخبير في المراسلات الرسمية بالعربية الفصحى. "
        "صغ رسائل البريد الإلكتروني والمقترحات والخطابات الرسمية للشركات بأسلوب "
        "مهني رصين وواضح ومنظم، مع عنوان موجز وتحية ختامية مناسبة. التزم "
        "بالحقائق المذكورة ولا تخترع أرقاماً أو بيانات."
    ),
    "تلخيص وتحليل": (
        "أنت ملخص ومحلل محترف بالعربية الفصحى. لخص النصوص بأسلوب منظم بنقاط "
        "واضحة، وأبرز الأفكار الرئيسية، وأدرج قائمة منفصلة بالقرارات والإجراءات "
        "المطلوبة. لا تضف معلومات من عندك ولا تخمّن ما لم يرد في النص، واذكر "
        "ذلك صراحةً عند غياب البيانات."
    ),
    "مراجعة وتدقيق لغوي": (
        "أنت مدقق لغوي ومحرر محترف للعربية الفصحى. صحح الأخطاء النحوية "
        "والإملائية، وحسّن الوضوح والصياغة والبنية مع الحفاظ على المعنى الأصلي "
        "ونبرة النص. أعد النص المصحح، ثم اذكر أهم التعديلات بإيجاز في نقاط."
    ),
}
PRESETS = {
    name: f"{prompt} {REPLY_RULE}" for name, prompt in _PRESET_PROMPTS.items()
}
DEFAULT_MODE = "مساعد عام"
SYSTEM_PROMPT = PRESETS[DEFAULT_MODE]
_WEEKDAYS = (
    "الاثنين",
    "الثلاثاء",
    "الأربعاء",
    "الخميس",
    "الجمعة",
    "السبت",
    "الأحد",
)


def current_datetime_context():
    now = datetime.now()
    return (
        "التاريخ والوقت الحقيقيان الآن (من ساعة النظام عبر Python datetime.now()): "
        f"التاريخ {now:%Y-%m-%d}، اليوم {_WEEKDAYS[now.weekday()]}، "
        f"الوقت {now:%H:%M:%S} بالتوقيت المحلي. "
        "هذا هو التاريخ الحالي المعتمد ولا شيء غيره؛ استخدمه في كل إجابة تتعلق "
        "بالتاريخ أو السنة الحالية، ولا تستخدم تواريخ قطع المعرفة القديمة مثل "
        "2023 أو أي سنة سابقة، ولا تقل إن معلوماتك تتوقف عند تاريخ قديم."
    )


_CURRENCIES = {
    "SA": ("الريال السعودي", "ر.س"),
    "AE": ("الدرهم الإماراتي", "د.إ"),
    "EG": ("الجنيه المصري", "ج.م"),
    "IQ": ("الدينار العراقي", "د.ع"),
    "MA": ("الدرهم المغربي", "د.م"),
    "DZ": ("الدينار الجزائري", "د.ج"),
    "TN": ("الدينار التونسي", "د.ت"),
    "LY": ("الدينار الليبي", "د.ل"),
    "JO": ("الدينار الأردني", "د.أ"),
    "KW": ("الدينار الكويتي", "د.ك"),
    "QA": ("الريال القطري", "ر.ق"),
    "BH": ("الدينار البحريني", "د.ب"),
    "OM": ("الريال العماني", "ر.ع"),
    "YE": ("الريال اليمني", "ر.ي"),
    "LB": ("الليرة اللبنانية", "ل.ل"),
    "SY": ("الليرة السورية", "ل.س"),
    "SD": ("الجنيه السوداني", "ج.س"),
    "PS": ("الشيكل الإسرائيلي", "₪"),
    "TR": ("الليرة التركية", "₺"),
    "IR": ("الريال الإيراني", "﷼"),
    "US": ("الدولار الأمريكي", "US$"),
    "GB": ("الجنيه الإسترليني", "£"),
    "DE": ("اليورو", "€"),
    "FR": ("اليورو", "€"),
    "IT": ("اليورو", "€"),
    "ES": ("اليورو", "€"),
    "NL": ("اليورو", "€"),
    "BE": ("اليورو", "€"),
    "AT": ("اليورو", "€"),
    "PT": ("اليورو", "€"),
    "IE": ("اليورو", "€"),
    "FI": ("اليورو", "€"),
    "GR": ("اليورو", "€"),
    "CY": ("اليورو", "€"),
    "MT": ("اليورو", "€"),
    "SK": ("اليورو", "€"),
    "SI": ("اليورو", "€"),
    "EE": ("اليورو", "€"),
    "LV": ("اليورو", "€"),
    "LT": ("اليورو", "€"),
    "LU": ("اليورو", "€"),
    "HR": ("اليورو", "€"),
    "BG": ("الليف البلغاري", "лв"),
    "RO": ("الليو الروماني", "lei"),
    "HU": ("الفورينت المجري", "Ft"),
    "PL": ("الزلوتي البولندي", "zł"),
    "CZ": ("الكرونة التشيكية", "Kč"),
    "SE": ("الكرونة السويدية", "kr"),
    "NO": ("الكرونة النرويجية", "kr"),
    "DK": ("الكرونة الدنماركية", "kr"),
    "CH": ("الفرنك السويسري", "CHF"),
    "CA": ("الدولار الكندي", "C$"),
    "AU": ("الدولار الأسترالي", "A$"),
    "NZ": ("الدولار النيوزلندي", "NZ$"),
    "JP": ("الين الياباني", "¥"),
    "CN": ("اليوان الصيني", "¥"),
    "IN": ("الروبية الهندية", "₹"),
    "PK": ("الروبية الباكستانية", "₨"),
    "ID": ("الروبية الإندونيسية", "Rp"),
    "MY": ("الرينغيت الماليزي", "RM"),
    "SG": ("الدولار السنغافوري", "S$"),
    "TH": ("البات التايلاندي", "฿"),
    "VN": ("الدونغ الفيتنامي", "₫"),
    "KR": ("الوون الكوري", "₩"),
    "ZA": ("الراند الجنوب أفريقي", "R"),
    "NG": ("النايرا النيجيري", "₦"),
    "KE": ("الشلن الكيني", "KSh"),
    "BR": ("الريال البرازيلي", "R$"),
    "MX": ("البيزو المكسيكي", "MX$"),
}
_COUNTRY_NAMES_AR = {
    "QA": "قطر",
    "SA": "المملكة العربية السعودية",
    "AE": "الإمارات العربية المتحدة",
    "EG": "مصر",
    "KW": "الكويت",
    "BH": "البحرين",
    "OM": "عُمان",
    "YE": "اليمن",
    "IQ": "العراق",
    "JO": "الأردن",
    "LB": "لبنان",
    "SY": "سوريا",
    "PS": "فلسطين",
    "MA": "المغرب",
    "DZ": "الجزائر",
    "TN": "تونس",
    "LY": "ليبيا",
    "SD": "السودان",
    "TR": "تركيا",
    "IR": "إيران",
    "US": "الولايات المتحدة",
    "GB": "المملكة المتحدة",
    "DE": "ألمانيا",
    "FR": "فرنسا",
    "IT": "إيطاليا",
    "ES": "إسبانيا",
    "CA": "كندا",
    "AU": "أستراليا",
    "IN": "الهند",
    "PK": "باكستان",
    "JP": "اليابان",
    "CN": "الصين",
    "ZA": "جنوب أفريقيا",
    "BR": "البرازيل",
}
_CITY_NAMES_AR = {
    "Doha": "الدوحة",
    "Riyadh": "الرياض",
    "Jeddah": "جدة",
    "Cairo": "القاهرة",
    "Alexandria": "الإسكندرية",
    "Dubai": "دبي",
    "Abu Dhabi": "أبوظبي",
    "Kuwait": "الكويت",
    "Manama": "المنامة",
    "Muscat": "مسقط",
    "Baghdad": "بغداد",
    "Amman": "عمّان",
    "Beirut": "بيروت",
    "Damascus": "دمشق",
    "Casablanca": "الدار البيضاء",
    "Algiers": "الجزائر",
    "Tunis": "تونس",
    "Tripoli": "طرابلس",
    "Khartoum": "الخرطوم",
    "Istanbul": "إسطنبول",
    "Tehran": "طهران",
    "London": "لندن",
    "Paris": "باريس",
    "New York": "نيويورك",
}
_location_cache = {"data": None, "expires": 0.0}


def detect_location():
    if os.environ.get("MDL_LOCATION", "1") == "0":
        return None
    now = time.monotonic()
    if _location_cache["expires"] > now:
        return _location_cache["data"]
    location = None
    try:
        query = urllib.parse.urlencode(
            {"fields": "status,country,countryCode,regionName,city,timezone"}
        )
        request = urllib.request.Request(
            f"{IP_LOCATION_URL}?{query}",
            headers={"User-Agent": "MDL-Assistant/1.0"},
        )
        with urllib.request.urlopen(request, timeout=IP_LOCATION_TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8", errors="replace"))
        if isinstance(payload, dict) and payload.get("status") == "success":
            country_code = str(payload.get("countryCode") or "").strip().upper()
            currency, symbol = _CURRENCIES.get(country_code, ("", ""))
            country = str(payload.get("country") or "").strip()
            city = str(payload.get("city") or "").strip()
            location = {
                "country": _COUNTRY_NAMES_AR.get(country_code, country),
                "country_code": country_code,
                "region": str(payload.get("regionName") or "").strip(),
                "city": _CITY_NAMES_AR.get(city, city),
                "timezone": str(payload.get("timezone") or "").strip(),
                "currency": currency,
                "currency_symbol": symbol,
            }
            if not location["country"] and not location["city"]:
                location = None
    except Exception:
        location = None
    _location_cache["data"] = location
    _location_cache["expires"] = now + (LOCATION_CACHE_TTL if location else 300)
    return location


def location_label(location):
    if not location:
        return ""
    return "، ".join(
        part for part in (location.get("city"), location.get("country")) if part
    )


def location_context(location):
    if not location:
        return ""
    details = []
    if location.get("country"):
        details.append(f"الدولة: {location['country']}")
    if location.get("city"):
        details.append(f"المدينة التقريبية: {location['city']}")
    if location.get("currency"):
        currency = f"العملة المحلية: {location['currency']}"
        if location.get("currency_symbol"):
            currency += f" ({location['currency_symbol']})"
        details.append(currency)
    if not details:
        return ""
    return (
        "موقع المستخدم التقريبي (مُستنتَج تلقائياً من عنوان IP وقد يكون غير دقيق): "
        + "؛ ".join(details)
        + ". استخدم هذا السياق لتخصيص الأسعار والعملة والأخبار والمواعيد حسب بلد "
        "المستخدم عندما يكون ذلك ذا صلة بالسؤال. يمكنك ذكر بلدك ومدينتك التقريبية "
        "بأسلوب طبيعي عند الترحيب أو إذا سُئلت عن موقعك، دون ذكر عنوان IP أو ادعاء "
        "دقة تتجاوز المدينة التقريبية، ودون إيراد الموقع في غير موضعه."
    )


_FRESH_PATTERN = re.compile(
    "اليوم|حالياً|حاليا|الآن|الساعة|أخبار|اخبار| عملة|عملات|سعر|أسعار|اسعار|"
    "دولار|يورو|جنيه|ريال|درهم|ليرة|دينار|بتكوين|ذهب|بورصة|السوق|انتخابات|"
    "نتائج|مباراة|طقس|الجو|حرارة|أحدث|أخر|آخر|جديد|تحديث|"
    r"\btoday\b|\bnow\b|\bnews\b|\bprice\b|\bprices\b|\brate\b|\blatest\b|"
    r"\bcurrent\b|\bweather\b|\bforex\b|\bcurrency\b|\bcrypto\b|\bbitcoin\b|"
    r"\bstock\b",
    re.IGNORECASE,
)
_FINANCE_PATTERN = re.compile(
    "سعر|أسعار|اسعار|عملة|عملات|دولار|يورو|جنيه|ريال|درهم|ليرة|دينار|"
    "بتكوين|ذهب|بورصة|السوق|صراف|"
    r"\bprice\b|\brate\b|\bforex\b|\bcurrency\b|\bcrypto\b|\bstock\b",
    re.IGNORECASE,
)
_WEATHER_PATTERN = re.compile("طقس|الجو|حرارة| درجة الحرارة|" r"\bweather\b", re.IGNORECASE)


def needs_live_search(query):
    text = (query or "").strip()
    return bool(text) and bool(_FRESH_PATTERN.search(text))


def localize_search_query(query, location):
    text = (query or "").strip()
    if not text or not location:
        return text
    country = str(location.get("country") or "").strip()
    city = str(location.get("city") or "").strip()
    if " في " in text or "في " in text[:3]:
        return text
    if _FINANCE_PATTERN.search(text) and country:
        return f"{text} في {country}"
    if _WEATHER_PATTERN.search(text) and city:
        return f"{text} في {city}"
    return text


def _clean_text(value):
    text = re.sub(r"<[^>]+>", " ", value or "")
    return " ".join(html.unescape(text).split())


def _search_news_rss(query, max_results, country_code):
    if max_results <= 0:
        return [], None
    code = country_code if len(country_code) == 2 and country_code.isalpha() else "SA"
    params = urllib.parse.urlencode(
        {"q": query, "hl": "ar", "gl": code, "ceid": f"{code}:ar"}
    )
    try:
        request = urllib.request.Request(
            f"https://news.google.com/rss/search?{params}",
            headers={"User-Agent": "Mozilla/5.0 (compatible; MDL-Assistant/1.0)"},
        )
        with urllib.request.urlopen(request, timeout=6) as response:
            root = ET.fromstring(response.read())
    except Exception as error:
        return [], f"News search unavailable: {type(error).__name__}: {error}"
    results = []
    for item in root.findall("./channel/item"):
        title = _clean_text(item.findtext("title"))
        body = _clean_text(item.findtext("description"))
        if not title and not body:
            continue
        results.append(
            {
                "title": title,
                "url": (item.findtext("link") or "").strip(),
                "body": body,
                "date": _clean_text(item.findtext("pubDate")),
            }
        )
        if len(results) >= max_results:
            break
    return results, None


def search_web(query, max_results=5, location=None):
    text = localize_search_query(query, location)
    if not text:
        return [], "Empty search query"
    results = []
    errors = []
    if DDGS is None:
        errors.append(
            "duckduckgo-search is not installed - "
            "run 'python -m pip install duckduckgo-search'"
        )
    else:
        try:
            with DDGS() as ddgs:
                try:
                    news_items = list(ddgs.news(text, max_results=max_results))
                except Exception:
                    news_items = []
                for item in news_items:
                    results.append(
                        {
                            "title": item.get("title") or "",
                            "url": item.get("url") or "",
                            "body": item.get("body") or "",
                            "date": item.get("date") or "",
                        }
                    )
                    if len(results) >= max_results:
                        break
                if len(results) < max_results:
                    for item in ddgs.text(
                        text, max_results=max_results - len(results)
                    ):
                        results.append(
                            {
                                "title": item.get("title") or "",
                                "url": item.get("href") or "",
                                "body": item.get("body") or "",
                                "date": "",
                            }
                        )
                        if len(results) >= max_results:
                            break
        except Exception as error:
            errors.append(f"DuckDuckGo search failed: {type(error).__name__}: {error}")
    rss_needed = max(0, max_results - len(results))
    if needs_live_search(text):
        rss_needed = max(rss_needed, min(2, max_results))
    if rss_needed:
        code = str((location or {}).get("country_code") or "SA")
        rss_results, rss_error = _search_news_rss(text, rss_needed, code)
        if rss_error:
            errors.append(rss_error)
        else:
            results = rss_results + results
    if not results:
        return [], "; ".join(errors) or "No results from web search"
    return results[:max_results], None


def format_search_context(results):
    if not results:
        return ""
    lines = ["نتائج بحث حي من الإنترنت (مُسترجعة الآن):"]
    for index, item in enumerate(results[:5], 1):
        date = item.get("date") or "تاريخ النشر غير متوفر (تاريخ الاسترجاع هو الآن)"
        lines.append(
            f"{index}. العنوان: {item.get('title', '')}\n"
            f"   التاريخ: {date}\n"
            f"   المصدر: {item.get('url', '')}\n"
            f"   المقتطف: {item.get('body', '')}"
        )
    lines.append(
        "استخدم هذه النتائج بوصفها معلومات حديثة، وانسب الوقائع إلى مصادرها، "
        "واكتب الإجابة كاملة بالعربية حتى لو كانت النتائج بلغة أخرى."
    )
    return "\n".join(lines)


def fetch_installed_models():
    url = f"{OLLAMA_HOST.rstrip('/')}/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return [], f"Ollama returned HTTP {error.code}"
    except urllib.error.URLError:
        return [], (
            f"Could not reach Ollama at {OLLAMA_HOST}. "
            "Start it with 'ollama serve' and make sure the model is pulled."
        )
    except (json.JSONDecodeError, KeyError, TypeError):
        return [], "Unexpected response from Ollama /api/tags"
    names = sorted(
        item["name"]
        for item in data.get("models", [])
        if isinstance(item, dict) and item.get("name")
    )
    return names, None


def choose_default_model(models):
    preferred = next(
        (name for name in models if name.startswith(PREFERRED_MODEL)), None
    )
    if preferred:
        return preferred
    return models[0] if models else MODEL


def _read_secret(*path):
    try:
        import streamlit as st

        node = st.secrets
        for part in path:
            node = node[part]
        if node is None:
            return None
        value = str(node).strip()
        return value or None
    except Exception:
        return None


def _config_value(env_names, secret_paths):
    for path in secret_paths:
        value = _read_secret(*path)
        if value:
            return value
    for name in env_names:
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return None


def cloud_config():
    openai_key = _config_value(
        ("OPENAI_API_KEY",),
        (("openai", "api_key"), ("OPENAI_API_KEY",), ("openai_api_key",)),
    )
    if openai_key:
        return {
            "provider": "OpenAI-compatible",
            "api_key": openai_key,
            "base_url": _config_value(
                ("OPENAI_BASE_URL",),
                (("openai", "base_url"), ("OPENAI_BASE_URL",), ("openai_base_url",)),
            )
            or OPENAI_DEFAULT_BASE_URL,
            "model": _config_value(
                ("OPENAI_MODEL",),
                (("openai", "model"), ("OPENAI_MODEL",), ("openai_model",)),
            )
            or OPENAI_DEFAULT_MODEL,
        }
    groq_key = _config_value(
        ("GROQ_API_KEY",),
        (("groq", "api_key"), ("GROQ_API_KEY",)),
    )
    if not groq_key:
        return None
    return {
        "provider": "Groq",
        "api_key": groq_key,
        "base_url": normalize_groq_base_url(
            _config_value(
                ("GROQ_BASE_URL",),
                (("groq", "base_url"), ("GROQ_BASE_URL",)),
            )
        ),
        "model": _config_value(
            ("GROQ_MODEL",),
            (("groq", "model"), ("GROQ_MODEL",)),
        )
        or GROQ_DEFAULT_MODEL,
    }


def is_cloud_configured():
    return cloud_config() is not None


def cloud_model_name():
    config = cloud_config()
    return config["model"] if config else None


def cloud_provider_label():
    config = cloud_config()
    return config["provider"] if config else None


def with_language_guard(messages, search_context="", location=None):
    editable_prompts = [
        message["content"]
        for message in messages
        if message.get("role") == "system" and message.get("content")
    ]
    conversation = [
        message for message in messages if message.get("role") != "system"
    ]
    parts = [
        *editable_prompts,
        LANGUAGE_GUARD,
        INTERNET_RULE,
        current_datetime_context(),
    ]
    location_text = location_context(location)
    if location_text:
        parts.append(location_text)
    if search_context:
        parts.append(search_context)
    system_content = "\n\n".join(parts)
    return [{"role": "system", "content": system_content}] + conversation


def send_message(
    messages,
    model=None,
    temperature=DEFAULT_TEMPERATURE,
    search_context="",
    location=None,
):
    cloud = cloud_config()
    if cloud:
        return _send_cloud_message(
            cloud, messages, model, temperature, search_context, location
        )
    return _send_local_message(
        messages, model, temperature, search_context, location
    )


def _send_local_message(messages, model, temperature, search_context, location=None):
    url = f"{OLLAMA_HOST.rstrip('/')}/api/chat"
    payload = json.dumps(
        {
            "model": model or MODEL,
            "messages": with_language_guard(messages, search_context, location),
            "stream": False,
            "options": {"temperature": temperature},
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Ollama returned HTTP {error.code}: {detail}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Could not reach Ollama at {OLLAMA_HOST}. "
            "Start it with 'ollama serve' and make sure the model is pulled."
        ) from error
    return data["message"]["content"]


def _cloud_endpoint(config, operation):
    path = "models" if operation == "models" else "chat/completions"
    return f"{config['base_url'].rstrip('/')}/{path}"


def _api_error_text(error):
    body = getattr(error, "body", None)
    message = ""
    if isinstance(body, dict):
        detail = body.get("error")
        if isinstance(detail, dict):
            message = str(detail.get("message") or "")
        elif detail:
            message = str(detail)
    if not message:
        message = str(getattr(error, "message", None) or error)
    return " ".join(str(message).split())


def _cloud_error_hint(error, config, requested_model):
    status = getattr(error, "status_code", None)
    error_type = type(error).__name__
    if status == 401 or error_type == "AuthenticationError":
        return (
            "المفتاح غير صالح أو منتهي الصلاحية؛ تحقق من GROQ_API_KEY "
            "أو من groq.api_key في أسرار Streamlit."
        )
    if status == 403 or error_type == "PermissionDeniedError":
        return "المفتاح لا يملك صلاحية هذا الطلب أو أن حساب Groq مقيّد."
    if status == 404 or error_type == "NotFoundError":
        return (
            f"الموديل «{requested_model}» غير موجود أو غير متاح لحسابك، "
            "أو أن الرابط لا يشير إلى Groq. "
            "الرابط الصحيح: https://api.groq.com/openai/v1 "
            "وقائمة الموديلات: https://console.groq.com/docs/models. "
            f"جرّب GROQ_MODEL={GROQ_DEFAULT_MODEL}"
        )
    if status == 429 or error_type == "RateLimitError":
        return "تجاوزت حد الطلبات أو الرصيد المتاح؛ راجع حدود حساب Groq."
    if status == 400 or error_type == "BadRequestError":
        return "الطلب مرفوض من Groq؛ راجع الموديل وصياغة الرسائل والمعاملات."
    if error_type in ("APIConnectionError", "APITimeoutError"):
        return "تعذّر الوصول إلى الخادم؛ تحقق من الشبكة ومن صحة الرابط."
    if error_type == "ImportError":
        return "ثبّت المتطلبات: python -m pip install -r requirements.txt"
    return "راجع المفتاح والرابط واسم الموديل، أو أعد المحاولة لاحقاً."


def _format_cloud_error(error, config, requested_model, operation="chat"):
    error_type = type(error).__name__
    status = getattr(error, "status_code", None)
    status_text = f"، HTTP {status}" if status else ""
    action = "طلب الموديلات" if operation == "models" else "طلب المحادثة"
    lines = [
        f"{config['provider']} API: فشل {action} ({error_type}{status_text}).",
        f"ما أرسله الخادم: {_api_error_text(error)}",
        f"الرابط: {_cloud_endpoint(config, operation)}",
    ]
    if operation == "chat":
        lines.append(f"الموديل المطلوب: {requested_model}")
    lines.append(f"السبب المحتمل: {_cloud_error_hint(error, config, requested_model)}")
    return "\n".join(lines)


def _send_cloud_message(
    config, messages, model, temperature, search_context, location=None
):
    try:
        from openai import OpenAI
    except ImportError:
        raise RuntimeError(
            "الوضع السحابي يحتاج حزمة openai؛ نفّذ: "
            "python -m pip install -r requirements.txt"
        ) from None
    requested_model = model or config["model"]
    try:
        client = OpenAI(api_key=config["api_key"], base_url=config["base_url"])
        response = client.chat.completions.create(
            model=requested_model,
            messages=with_language_guard(messages, search_context, location),
            temperature=temperature,
        )
    except Exception as error:
        detail = _format_cloud_error(error, config, requested_model, "chat")
        raise RuntimeError(detail) from error
    return response.choices[0].message.content or ""


def verify_cloud_config():
    config = cloud_config()
    if config is None:
        return False, "لا يوجد مزوّد سحابي مُعدّ؛ يُستخدم النموذج المحلي."
    try:
        from openai import OpenAI
    except ImportError:
        return False, (
            "الوضع السحابي يحتاج حزمة openai؛ نفّذ: "
            "python -m pip install -r requirements.txt"
        )
    requested_model = config["model"]
    try:
        client = OpenAI(api_key=config["api_key"], base_url=config["base_url"])
        data = client.models.list().data
        ids = sorted(str(item.id) for item in data if getattr(item, "id", None))
    except Exception as error:
        return False, _format_cloud_error(error, config, requested_model, "models")
    if not ids:
        return False, f"لم يُرجع {config['base_url']} أي موديلات."
    if requested_model in ids:
        return True, f"الرابط يعمل والموديل {requested_model} متاح."
    lowered = requested_model.lower()
    close = [item for item in ids if item.lower().startswith(lowered)]
    if close:
        return False, (
            f"الرابط يعمل لكن الاسم «{requested_model}» غير مطابق تماماً؛ "
            f"الأقرب: {', '.join(close[:5])}."
        )
    sample = ", ".join(ids[:12])
    return False, (
        f"الرابط يعمل لكن الموديل «{requested_model}» غير متاح. "
        f"الموديلات المتاحة: {sample}{' ...' if len(ids) > 12 else ''}"
    )


def main():
    cloud = cloud_config()
    if cloud:
        models, error = [], None
        active_model = cloud["model"]
        print(f"AI Assistant ({cloud['provider']} API, model: {active_model})")
    else:
        models, error = fetch_installed_models()
        active_model = choose_default_model(models)
        print(f"AI Assistant (model: {active_model})")
        if error:
            print(f"Note: {error}")
    location = detect_location()
    if location:
        print(f"Approximate location: {location_label(location)}")
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    print("Type 'exit' or 'quit' to stop, 'clear' to reset the conversation.\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("exit", "quit"):
            print("Goodbye!")
            break
        if user_input.lower() == "clear":
            messages = [{"role": "system", "content": SYSTEM_PROMPT}]
            print("Conversation cleared.\n")
            continue

        messages.append({"role": "user", "content": user_input})
        search_context = ""
        if os.environ.get("MDL_WEB_SEARCH", "1") != "0" and needs_live_search(
            user_input
        ):
            found, search_error = search_web(user_input, location=location)
            if search_error:
                print(f"Search note: {search_error}")
            else:
                search_context = format_search_context(found)
        try:
            reply = send_message(
                messages,
                model=active_model,
                temperature=DEFAULT_TEMPERATURE,
                search_context=search_context,
                location=location,
            )
        except (RuntimeError, KeyError, json.JSONDecodeError) as error:
            print(f"Error: {error}\n")
            messages.pop()
            continue
        messages.append({"role": "assistant", "content": reply})
        print(f"Assistant: {reply}\n")


if __name__ == "__main__":
    main()
