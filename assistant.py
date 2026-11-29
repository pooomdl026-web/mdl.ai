import json
import os
import urllib.error
import urllib.parse
import urllib.request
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
GROQ_DEFAULT_MODEL = "llama-3.3-70b-versatile"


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
    "قدّم رداً واحداً مباشراً وموجزاً لكل رسالة، دون تحية افتتاحية أو تعريف "
    "بنفسك أو تكرار للسؤال أو إضافة ردود وهمية من طرف آخر."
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


def search_web(query, max_results=5):
    if DDGS is None:
        return [], (
            "duckduckgo-search is not installed - "
            "run 'python -m pip install duckduckgo-search'"
        )
    results = []
    try:
        with DDGS() as ddgs:
            try:
                news_items = list(ddgs.news(query, max_results=max_results))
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
                for item in ddgs.text(query, max_results=max_results - len(results)):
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
        return [], f"Web search unavailable: {type(error).__name__}: {error}"
    return results, None


def format_search_context(results):
    if not results:
        return ""
    lines = ["نتائج بحث حي من الإنترنت (DuckDuckGo، مُسترجعة الآن):"]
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


def with_language_guard(messages, search_context=""):
    editable_prompts = [
        message["content"]
        for message in messages
        if message.get("role") == "system" and message.get("content")
    ]
    conversation = [
        message for message in messages if message.get("role") != "system"
    ]
    parts = [*editable_prompts, LANGUAGE_GUARD, current_datetime_context()]
    if search_context:
        parts.append(search_context)
    system_content = "\n\n".join(parts)
    return [{"role": "system", "content": system_content}] + conversation


def send_message(
    messages, model=None, temperature=DEFAULT_TEMPERATURE, search_context=""
):
    cloud = cloud_config()
    if cloud:
        return _send_cloud_message(cloud, messages, model, temperature, search_context)
    return _send_local_message(messages, model, temperature, search_context)


def _send_local_message(messages, model, temperature, search_context):
    url = f"{OLLAMA_HOST.rstrip('/')}/api/chat"
    payload = json.dumps(
        {
            "model": model or MODEL,
            "messages": with_language_guard(messages, search_context),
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
            "جرّب GROQ_MODEL=llama-3.3-70b-versatile"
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


def _send_cloud_message(config, messages, model, temperature, search_context):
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
            messages=with_language_guard(messages, search_context),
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
        if os.environ.get("MDL_WEB_SEARCH", "1") != "0":
            found, search_error = search_web(user_input)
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
            )
        except (RuntimeError, KeyError, json.JSONDecodeError) as error:
            print(f"Error: {error}\n")
            messages.pop()
            continue
        messages.append({"role": "assistant", "content": reply})
        print(f"Assistant: {reply}\n")


if __name__ == "__main__":
    main()
