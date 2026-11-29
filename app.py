import streamlit as st

from assistant import (
    DEFAULT_MODE,
    OLLAMA_HOST,
    PREFERRED_MODEL,
    PRESETS,
    build_image_prompt,
    choose_default_model,
    client_ip_from_headers,
    cloud_model_name,
    cloud_provider_label,
    detect_location,
    fetch_installed_models,
    format_search_context,
    generate_image,
    is_cloud_configured,
    location_from_coordinates,
    location_label,
    location_needs_prompt,
    needs_live_search,
    parse_manual_location,
    search_web,
    send_message,
    verify_cloud_config,
    wants_image,
)

st.set_page_config(
    page_title="ALAN. ai",
    layout="centered",
    initial_sidebar_state="collapsed",
)

APP_CSS = """
<style>
  :root {
    --mdl-bg: #0e1015;
    --mdl-surface: #1a1e26;
    --mdl-user: #233044;
    --mdl-text: #e9edf4;
    --mdl-muted: #9aa4b5;
    --mdl-accent: #6a9bff;
  }
  html, body, [data-testid="stAppViewContainer"],
  [data-testid="stHeader"] {
    background-color: var(--mdl-bg) !important;
  }
  [data-testid="stAppViewContainer"] section[data-testid="stMain"] {
    background: transparent !important;
  }
  .block-container { max-width: 820px; }
  [data-testid="stHeader"] { background: var(--mdl-bg) !important; }
[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"], .stDeployButton, #MainMenu, footer { display: none !important; }
footer, [data-testid="stFooter"], .viewerBadge_containerr5tak, .styles_viewerBadge1yB5_, .stActionButton, a[href*="streamlit.io"] { display: none !important; visibility: hidden !important; opacity: 0 !important; pointer-events: none !important; }
html, body, .stApp, [data-testid="stAppViewContainer"] { background-color: #0e1015 !important; }
  [data-testid="stChatMessage"] {
    direction: rtl !important;
    unicode-bidi: isolate !important;
    max-width: 86%;
    margin: .6rem 0;
    padding: .5rem .9rem;
    border: 1px solid rgba(255, 255, 255, .07);
    border-radius: 16px;
    background: var(--mdl-surface);
    box-shadow: none;
    overflow-wrap: anywhere;
  }
  [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
    background: var(--mdl-user);
    border-color: rgba(106, 155, 255, .28);
    margin-left: auto;
    margin-right: 0;
    border-bottom-right-radius: 5px;
  }
  [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) {
    margin-right: auto;
    margin-left: 0;
    border-bottom-left-radius: 5px;
  }
  [data-testid="stChatMessage"] [data-testid^="chatAvatarIcon"],
  [data-testid="stChatMessage"] [data-testid^="stAvatar"],
  [data-testid="stChatMessage"] .stAvatarContainer { display: none !important; }

  [data-testid="stChatMessageContent"] {
    direction: rtl !important;
    text-align: right !important;
    unicode-bidi: isolate !important;
    padding: .1rem .2rem;
    color: var(--mdl-text);
    font-size: .96rem;
    line-height: 1.9;
    overflow-wrap: break-word;
    word-break: normal;
  }
  [data-testid="stChatMessage"] .stCaption {
    color: var(--mdl-muted) !important;
    font-size: .75rem !important;
    margin: 0 0 .25rem !important;
  }
  [data-testid="stChatMessageContent"] p { margin: 0 0 .5rem; }
  [data-testid="stChatMessageContent"] p:last-child { margin-bottom: 0; }
  [data-testid="stChatMessageContent"] h1,
  [data-testid="stChatMessageContent"] h2,
  [data-testid="stChatMessageContent"] h3 { margin: .7rem 0 .4rem; line-height: 1.4; }
  [data-testid="stChatMessageContent"] ul,
  [data-testid="stChatMessageContent"] ol {
    direction: rtl !important;
    text-align: right !important;
    unicode-bidi: isolate !important;
    list-style-position: outside !important;
    padding-inline-start: 1.4rem !important;
    margin: .4rem 0 .6rem;
  }
  [data-testid="stChatMessageContent"] li {
    direction: rtl !important;
    unicode-bidi: isolate !important;
    display: list-item !important;
    margin: .2rem 0;
    padding-inline-start: .15rem;
    line-height: 1.8;
  }
  [data-testid="stChatMessageContent"] li::marker {
    color: var(--mdl-accent);
    white-space: nowrap;
  }
  [data-testid="stChatMessageContent"] blockquote {
    border-inline-start: 3px solid var(--mdl-accent);
    padding-inline-start: .75rem;
    color: var(--mdl-muted);
    margin: .5rem 0;
  }
  [data-testid="stChatMessageContent"] code,
  [data-testid="stChatMessageContent"] pre {
    direction: ltr !important;
    text-align: left !important;
    unicode-bidi: isolate !important;
  }
  [data-testid="stChatMessageContent"] code {
    background: rgba(106, 155, 255, .14);
    color: #dbe7ff;
    padding: .12rem .38rem;
    border-radius: 6px;
    font-size: .9em;
  }
  [data-testid="stChatMessageContent"] pre {
    background: #0a0d12;
    border: 1px solid rgba(255, 255, 255, .08);
    border-radius: 10px;
    padding: .75rem .9rem;
    max-width: 100%;
    overflow-x: auto;
  }
  [data-testid="stChatMessageContent"] pre code {
    background: transparent;
    padding: 0;
  }
  [data-testid="stChatMessageContent"] img {
    max-width: 100% !important;
    height: auto !important;
    border-radius: 12px !important;
    display: block;
  }
  [data-testid="stChatMessageContent"] .stDownloadButton {
    margin-top: .4rem;
  }
  [data-testid="stChatMessageContent"] table {
    border-collapse: collapse;
    width: 100%;
    max-width: 100%;
  }
  [data-testid="stChatMessageContent"] th,
  [data-testid="stChatMessageContent"] td {
    border: 1px solid rgba(255, 255, 255, .12);
    padding: .35rem .55rem;
  }

  [data-testid="stChatInput"] textarea,
  textarea[data-testid="stChatInputTextArea"] {
    direction: rtl !important;
    text-align: right !important;
    unicode-bidi: plaintext !important;
    background: var(--mdl-surface) !important;
    border: 1px solid rgba(255, 255, 255, .12) !important;
    border-radius: 14px !important;
    padding: .7rem 1rem;
    color: var(--mdl-text);
  }
  [data-testid="stChatInput"] textarea::placeholder { color: var(--mdl-muted); }

  .st-key-location_prompt_card {
    background: var(--mdl-surface) !important;
    border: 1px solid rgba(106, 155, 255, .32) !important;
    border-radius: 18px !important;
    padding: 1rem 1.1rem !important;
    margin: .8rem 0 1rem !important;
  }
  .st-key-location_prompt_card h1,
  .st-key-location_prompt_card h2,
  .st-key-location_prompt_card h3 { margin-top: 0 !important; }

  @media (max-width: 1024px) {
    .block-container { max-width: 760px; }
    .st-key-location_prompt_card { padding: .85rem !important; }
  }
  @media (max-width: 640px) {
    .block-container { max-width: 100%; padding-left: .8rem; padding-right: .8rem; }
    [data-testid="stChatMessage"] { max-width: 100%; }
    [data-testid="stChatMessageContent"] { font-size: .94rem; }
    [data-testid="stChatMessageContent"] table { display: block; overflow-x: auto; }
    .st-key-location_prompt_card { margin: .6rem 0 !important; padding: .75rem !important; }
  }
</style>
"""

st.html(APP_CSS)


GEO_HTML = """
<div class="mdl-geo">
  <button id="mdl-geo-btn" type="button">استخدام موقع المتصفح</button>
  <span id="mdl-geo-status" role="status"></span>
</div>
"""

GEO_CSS = """
.mdl-geo { display: flex; flex-direction: column; gap: .35rem; }
.mdl-geo button {
  background: var(--st-primary-color, #6a9bff);
  color: #fff;
  border: 0;
  border-radius: 10px;
  padding: .45rem .7rem;
  font-size: .9rem;
  cursor: pointer;
}
.mdl-geo button:hover { filter: brightness(1.1); }
.mdl-geo span {
  color: var(--st-text-color, #e9edf4);
  font-size: .8rem;
  line-height: 1.5;
}
"""

GEO_JS = """\
export default function (component) {
  const { parentElement, setTriggerValue } = component
  const button = parentElement.querySelector("#mdl-geo-btn")
  const status = parentElement.querySelector("#mdl-geo-status")
  if (!button || !status) return

  button.onclick = () => {
    status.textContent = "في انتظار موافقتك على الموقع..."
    if (!navigator.geolocation) {
      status.textContent = "المتصفح لا يدعم تحديد الموقع."
      setTriggerValue("location", { error: "المتصفح لا يدعم تحديد الموقع." })
      return
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const coords = position.coords
        status.textContent = "تم الحصول على الموقع."
        setTriggerValue("location", {
          lat: coords.latitude,
          lon: coords.longitude,
          accuracy: coords.accuracy
        })
      },
      (error) => {
        const messages = {
          1: "لم تمنح إذن الموقع؛ يمكنك استخدام التحديد اليدوي.",
          2: "الموقع غير متاح حالياً من المتصفح.",
          3: "انتهت مهلة تحديد الموقع."
        }
        const message = messages[error.code] || "تعذّر تحديد موقع المتصفح."
        status.textContent = message
        setTriggerValue("location", { error: message })
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 }
    )
  }
  return () => { button.onclick = null }
}
"""

_GEO_COMPONENT = st.components.v2.component(
    "mdl_browser_geolocation", html=GEO_HTML, css=GEO_CSS, js=GEO_JS
)


def browser_location_button(key=None):
    return _GEO_COMPONENT(key=key, on_location_change=lambda: None)


def render_message(message, key_suffix):
    role = message["role"]
    label = "ALAN. ai" if role == "assistant" else "أنت"
    with st.chat_message(role):
        st.caption(label)
        if message.get("content"):
            st.markdown(message["content"])
        if message.get("image"):
            mime = message.get("mime") or "image/png"
            extension = ".png" if "png" in mime else ".jpg"
            st.image(
                message["image"],
                width="stretch",
                alt=message.get("prompt") or "صورة مولّدة",
            )
            st.download_button(
                "تحميل الصورة",
                data=message["image"],
                file_name=f"alan-image-{key_suffix}{extension}",
                mime=mime,
                key=f"download_image_{key_suffix}",
            )


@st.cache_data(ttl=30)
def model_catalog():
    return fetch_installed_models()


@st.cache_data(ttl=300)
def cloud_diagnostics():
    return verify_cloud_config()


def user_location(client_ip=None):
    return detect_location(client_ip)


def apply_preset():
    st.session_state["system_prompt"] = PRESETS[st.session_state["work_mode"]]


def start_new_chat():
    st.session_state["messages"] = []
    st.session_state["work_mode"] = DEFAULT_MODE
    st.session_state["system_prompt"] = PRESETS[DEFAULT_MODE]


st.session_state.setdefault("messages", [])
st.session_state.setdefault("work_mode", DEFAULT_MODE)
st.session_state.setdefault("system_prompt", PRESETS[DEFAULT_MODE])
st.session_state.setdefault("location_declined", False)
st.session_state.setdefault("location_prompt_seen", False)
st.session_state.setdefault("manual_location", None)
st.session_state.setdefault("geo_location", None)
st.session_state.setdefault("location_source", "auto")
st.session_state.setdefault("geo_status", "")
st.session_state.setdefault("loc_quick_widget", "")
use_location = True


def skip_location_prompt():
    st.session_state["location_declined"] = True
    st.session_state["location_prompt_seen"] = True


def show_location_prompt():
    st.session_state["location_declined"] = False
    st.session_state["location_prompt_seen"] = False

with st.sidebar:
    st.subheader("ALAN. ai")
    st.button(
        "محادثة جديدة",
        type="primary",
        width="stretch",
        icon=":material/add:",
        on_click=start_new_chat,
        key="new_chat",
    )
    if st.session_state["manual_location"] and not st.session_state["loc_quick_widget"]:
        st.session_state["loc_quick_widget"] = location_label(
            st.session_state["manual_location"]
        )

    def apply_quick_location():
        manual = parse_manual_location(st.session_state["loc_quick_widget"])
        if not manual["uncertain"]:
            st.session_state["manual_location"] = manual
            st.session_state["location_source"] = "manual"
            st.session_state["loc_quick_widget"] = location_label(manual)

    def reset_location():
        st.session_state["manual_location"] = None
        st.session_state["geo_location"] = None
        st.session_state["location_source"] = "auto"
        st.session_state["geo_status"] = ""
        st.session_state["loc_quick_widget"] = ""

    def preset_location(value):
        def apply():
            st.session_state["loc_quick_widget"] = value
            st.session_state["manual_location"] = parse_manual_location(value)
            st.session_state["location_source"] = "manual"

        return apply

    choice = st.session_state["location_source"]
    if choice == "manual" and st.session_state["manual_location"]:
        location = st.session_state["manual_location"]
    elif choice == "browser" and st.session_state["geo_location"]:
        location = st.session_state["geo_location"]
    else:
        location = user_location(client_ip_from_headers())
    source_labels = {"manual": "يدوي", "browser": "من المتصفح", "auto": "تلقائي"}

    with st.expander("الموقع", expanded=False):
        st.caption(
            f"الحالة ({source_labels.get(choice, 'تلقائي')}): "
            f"{location_label(location)}"
        )
        if location and location.get("note"):
            st.caption(location["note"])
        st.caption("اكتب «المدينة، البلد» أو البلد وحده؛ يُحفظ للجلسة الحالية.")
        st.text_input(
            "الموقع",
            key="loc_quick_widget",
            placeholder="مثال: الدوحة، قطر",
            label_visibility="collapsed",
        )
        st.button(
            "اعتماد الموقع",
            width="stretch",
            key="apply_location",
            on_click=apply_quick_location,
        )
        st.caption("أو اختر سريعاً:")
        presets = (
            ("الدوحة", "الدوحة، قطر"),
            ("الرياض", "الرياض، السعودية"),
            ("القاهرة", "القاهرة، مصر"),
            ("دبي", "دبي، الإمارات"),
        )
        for column, (label, value) in zip(st.columns(4), presets):
            with column:
                st.button(
                    label,
                    width="stretch",
                    key=f"preset_{label}",
                    on_click=preset_location(value),
                )
        st.button(
            "تفعيل موقع المتصفح",
            width="stretch",
            key="show_location_prompt_btn",
            on_click=show_location_prompt,
        )
        st.button(
            "العودة للتلقائي",
            width="stretch",
            key="reset_location",
            disabled=choice == "auto",
            on_click=reset_location,
        )

    with st.expander("الإعدادات", expanded=False):
        use_cloud = is_cloud_configured()
        if use_cloud:
            model_options = [cloud_model_name()]
            fetch_error = None
            installed_models = []
            fallback_model = model_options[0]
        else:
            installed_models, fetch_error = model_catalog()
            model_options = list(installed_models)
            if PREFERRED_MODEL not in model_options:
                model_options.append(PREFERRED_MODEL)
            fallback_model = next(
                (name for name in model_options if name.startswith(PREFERRED_MODEL)),
                choose_default_model(installed_models),
            )
        if st.session_state.get("active_model") not in model_options:
            st.session_state["active_model"] = fallback_model
        active_model = st.selectbox("النموذج", model_options, key="active_model")

        if use_cloud:
            st.caption(f"{cloud_provider_label()} API · {active_model}")
            connection_ok, connection_details = cloud_diagnostics()
            st.caption(
                ("الاتصال سليم: " if connection_ok else "تحقق من الإعدادات: ")
                + connection_details.splitlines()[0]
            )
        elif fetch_error:
            st.warning(fetch_error)
        elif active_model in installed_models:
            st.caption(f"{active_model} جاهز محلياً")
        else:
            st.caption(f"النموذج غير مثبت: ollama pull {active_model}")
        if not use_cloud:
            st.caption(f"Ollama · {OLLAMA_HOST}")

        st.selectbox(
            "وضع العمل",
            list(PRESETS),
            key="work_mode",
            on_change=apply_preset,
        )
        st.text_area("تعليمات النظام", key="system_prompt", height=110)

welcome = st.container()

if not st.session_state.messages:
    with welcome:
        st.title("ALAN. ai")
        st.caption("مساعدك الذكي بالعربية")

show_location_card = (
    use_location
    and not st.session_state["location_declined"]
    and st.session_state["location_source"] == "auto"
    and location_needs_prompt(location)
)
if show_location_card:
    with st.container(border=True, key="location_prompt_card"):
        st.subheader("تفعيل موقعك؟")
        st.caption(
            "السماح للمتصفح بتحديد موقعك يجعل الوقت ومواقيت الصلاة والعملة "
            "والأسعار والأخبار أقرب إلى بلدك، ويمكنك المتابعة بدون تفعيل."
        )
        geo_result = browser_location_button(key="geo_main")
        payload = getattr(geo_result, "location", None)
        if isinstance(payload, dict) and payload:
            if payload.get("error"):
                st.session_state["geo_status"] = str(payload["error"])
            elif "lat" in payload and "lon" in payload:
                found = location_from_coordinates(
                    payload["lat"], payload["lon"], payload.get("accuracy")
                )
                if found and not found["uncertain"]:
                    st.session_state["geo_location"] = found
                    st.session_state["location_source"] = "browser"
                    st.session_state["geo_status"] = ""
                else:
                    st.session_state["geo_status"] = (
                        "تعذّر تأكيد البلد والمدينة من إحداثيات المتصفح؛ "
                        "استخدم التحديد اليدوي من القائمة الجانبية."
                    )
            st.rerun()
        if st.session_state["geo_status"]:
            st.caption(st.session_state["geo_status"])
        st.button(
            "متابعة بدون تفعيل",
            width="stretch",
            key="skip_location",
            on_click=skip_location_prompt,
        )

for index, message in enumerate(st.session_state.messages):
    render_message(message, index)

user_input = st.chat_input("اكتب رسالتك...", submit_mode="disable")

if user_input:
    welcome.empty()
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.caption("أنت")
        st.markdown(user_input)

    image_handled = False
    if wants_image(user_input):
        prompt = build_image_prompt(user_input, location)
        with st.spinner("جاري توليد الصورة..."):
            try:
                generated = generate_image(prompt, location)
            except RuntimeError as error:
                generated = None
                generation_error = str(error)
        if generated:
            reply = (
                "تم توليد الصورة من الوصف: " + prompt + "\n\n"
                f"المصدر: {generated['source']}."
            )
            message = {
                "role": "assistant",
                "content": reply,
                "image": generated["image"],
                "mime": generated["mime"],
                "prompt": prompt,
            }
        else:
            message = {
                "role": "assistant",
                "content": generation_error,
            }
        st.session_state.messages.append(message)
        render_message(message, len(st.session_state.messages) - 1)
        image_handled = True

    if not image_handled:
        request_messages = [
            {"role": "system", "content": st.session_state["system_prompt"]}
        ] + st.session_state.messages

        search_context = ""
        if needs_live_search(user_input):
            with st.spinner("جاري البحث..."):
                found, search_error = search_web(user_input, location=location)
            if search_error:
                st.caption(f"البحث الحي غير متاح: {search_error}")
            else:
                search_context = format_search_context(found)

        cloud_error = False
        with st.spinner("جاري التفكير..."):
            try:
                reply = send_message(
                    request_messages,
                    model=active_model,
                    search_context=search_context,
                    location=location,
                )
            except RuntimeError as error:
                reply = f"تعذّر الحصول على الرد:\n\n{error}"
                cloud_error = True
            except Exception as error:
                reply = f"تعذّر الحصول على الرد: {type(error).__name__}: {error}"

        if cloud_error and is_cloud_configured():
            connection_ok, connection_details = cloud_diagnostics()
            with st.expander("تشخيص الاتصال بالمزوّد السحابي"):
                st.write(
                    ("الاتصال سليم: " if connection_ok else "يحتاج إصلاحاً: ")
                    + connection_details
                )

        st.session_state.messages.append({"role": "assistant", "content": reply})
        render_message(
            st.session_state.messages[-1], len(st.session_state.messages) - 1
        )
