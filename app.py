import streamlit as st
import streamlit.components.v1 as components
import os
import json
import base64
import fitz
from datetime import datetime, date, timedelta

try:
    from checker_engine import evaluate_student_copy
    from pdf_maker import generate_checked_pdf
    MODULES_READY = True
except ImportError:
    MODULES_READY = False

st.set_page_config(page_title="CBSE AI Smart Test Portal", page_icon="📝", layout="centered")

st.markdown("""
    <style>
    .main-header {
        text-align: center; padding: 15px;
        background: linear-gradient(90deg, #1e3c72 0%, #2a5298 100%);
        color: white; border-radius: 12px; margin-bottom: 18px;
    }
    .test-card {
        background-color: #f8f9fa; padding: 12px 15px;
        border-radius: 10px; border-left: 5px solid #2a5298; margin-bottom: 8px;
    }
    .cooldown-box {
        background-color: #fff3cd; border: 1px solid #ffeeba; color: #856404;
        padding: 12px; border-radius: 8px; margin-bottom: 15px;
        font-weight: bold; text-align: center;
    }
    </style>
""", unsafe_allow_html=True)

st.markdown("""
    <div class="main-header">
        <h2>📝 CBSE AI Test & Copy Checking Portal</h2>
        <p style="margin:0; font-size:13px;">Class 9th & 10th | 21 Tests Per Subject | Live Timer + AI Solutions</p>
    </div>
""", unsafe_allow_html=True)

def load_settings():
    default_settings = {
        "retest_cooldown_minutes": 30,
        "Class_9": {
            "Science": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 90},
            "Mathematics": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 90},
            "Social Science": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 90},
            "English": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 90},
        },
        "Class_10": {
            "Science": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 90},
            "Mathematics": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 90},
            "Social Science": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 90},
            "English": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 90},
        }
    }
    if os.path.exists("settings.json"):
        try:
            with open("settings.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default_settings
    return default_settings

CONFIG = load_settings()
if "custom_cooldown" not in st.session_state:
    st.session_state["custom_cooldown"] = CONFIG.get("retest_cooldown_minutes", 30)

api_key = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""
with st.sidebar:
    st.header("⚙️ Teacher Control Panel")
    if not api_key:
        api_key = st.text_input("Gemini API Key डालें:", type="password")
    admin_pass = st.text_input("Admin Password:", type="password")
    if admin_pass == "Kartal@2027":
        st.success("Admin Mode चालू")
        new_cd = st.number_input("रीटेस्ट इंतज़ार (मिनट):", 0, 180, int(st.session_state["custom_cooldown"]), 5)
        if st.button("समय अपडेट करें"):
            st.session_state["custom_cooldown"] = new_cd
            st.success(f"अब इंतज़ार {new_cd} मिनट है!")

COOLDOWN_MINS = st.session_state["custom_cooldown"]
SUBJECT_PREFIXES = {"Science": "Science", "Mathematics": "Maths", "Social Science": "SST", "English": "English"}

def build_21_tests(class_key, subject_name):
    sub_cfg = CONFIG[class_key][subject_name]
    prefix = SUBJECT_PREFIXES[subject_name]
    base_date = datetime.strptime(sub_cfg["start_date"], "%Y-%m-%d").date()
    test_list = []
    for i in range(1, 22):
        num_str = f"{i:02d}"
        t_date = base_date + timedelta(days=(i - 1) * sub_cfg["gap_days"])
        test_list.append({
            "title": f"{prefix} - Test {num_str}",
            "date": t_date.strftime("%Y-%m-%d"),
            "duration_mins": sub_cfg["duration_mins"],
            "paper": f"{prefix}_Test_{num_str}.pdf",
            "ms": f"{prefix}_MS.pdf"
        })
    return test_list

def render_live_exam_screen(paper_path, duration_mins, test_title):
    doc = fitz.open(paper_path)
    pages_html = ""
    for i in range(len(doc)):
        pix = doc.load_page(i).get_pixmap(dpi=130)
        b64_img = base64.b64encode(pix.tobytes("png")).decode("utf-8")
        pages_html += f'<img src="data:image/png;base64,{b64_img}" style="width:100%; margin-bottom:12px; background:white;" />'
    exam_html = f"""
    <!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body {{ margin:0; padding:0; font-family:Arial; background:#525659; }}
        .sticky-timer-bar {{ position:fixed; top:0; left:0; width:100%; background:#b71c1c; color:white; padding:10px 15px; box-sizing:border-box; display:flex; justify-content:space-between; align-items:center; z-index:9999; }}
        .timer-text {{ font-size:18px; font-weight:bold; background:rgba(0,0,0,0.3); padding:4px 10px; border-radius:6px; }}
        #pdf-container {{ margin-top:52px; height:570px; overflow-y:auto; padding:10px; text-align:center; }}
    </style></head><body>
    <div class="sticky-timer-bar"><span>⏱️ {test_title}</span><span class="timer-text" id="countdown">00:00:00</span></div>
    <div id="pdf-container">{pages_html}</div>
    <script>
        let totalSeconds = {duration_mins} * 60;
        const timerEl = document.getElementById('countdown');
        function updateTimer() {{
            if (totalSeconds <= 0) {{ timerEl.innerHTML = "⏰ TIME UP!"; return; }}
            let h = Math.floor(totalSeconds/3600), m = Math.floor((totalSeconds%3600)/60), s = totalSeconds%60;
            timerEl.innerHTML = String(h).padStart(2,'0')+":"+String(m).padStart(2,'0')+":"+String(s).padStart(2,'0');
            totalSeconds--;
        }}
        updateTimer(); setInterval(updateTimer, 1000);
    </script></body></html>
    """
    components.html(exam_html, height=640, scrolling=False)
def check_cooldown():
    last_submit = st.session_state.get("last_submit_time")
    if last_submit and COOLDOWN_MINS > 0:
        elapsed = datetime.now() - last_submit
        wait_period = timedelta(minutes=COOLDOWN_MINS)
        if elapsed < wait_period:
            rem = wait_period - elapsed
            return True, f"{rem.seconds // 60} मिनट {rem.seconds % 60} सेकंड"
    return False, ""

tab9, tab10 = st.tabs(["📘 Class 9th", "📗 Class 10th"])

def render_class_portal(class_key, class_label):
    is_in_cooldown, time_left_str = check_cooldown()
    if is_in_cooldown:
        st.markdown(f'<div class="cooldown-box">⏳ नया टेस्ट शुरू करने के लिए कृपया <b>{time_left_str}</b> इंतज़ार करें।</div>', unsafe_allow_html=True)

    st.subheader(f"{class_label} - विषय (Subject) चुनें")
    selected_subject = st.selectbox("अपना विषय चुनें:", list(SUBJECT_PREFIXES.keys()), key=f"sub_{class_key}")
    tests = build_21_tests(class_key, selected_subject)
    today = date.today()
    unlocked_tests = []
    active_exam = st.session_state.get(f"active_exam_{class_key}")

    with st.expander("📋 सभी 21 टेस्ट की लिस्ट खोलें / बंद करें", expanded=True):
        for idx, t in enumerate(tests):
            is_unlocked = today >= datetime.strptime(t["date"], "%Y-%m-%d").date()
            paper_path = os.path.join("test_papers", class_key, t["paper"])
            st.markdown(f'<div class="test-card"><b>{t["title"]}</b> | 📅 {t["date"]} | ⏱️ {t["duration_mins"]} मिनट</div>', unsafe_allow_html=True)
            col1, col2 = st.columns([1, 1])
            with col1:
                if is_unlocked:
                    if os.path.exists(paper_path):
                        if st.button("▶️ टेस्ट शुरू करें", disabled=(active_exam is not None or is_in_cooldown), key=f"st_{class_key}_{selected_subject}_{idx}"):
                            st.session_state[f"active_exam_{class_key}"] = t
                            st.rerun()
                    else:
                        st.caption(f"⚠️ `{t['paper']}` अपलोड करें")
                else:
                    st.button("🔒 Locked", disabled=True, key=f"lk_{class_key}_{selected_subject}_{idx}")
            with col2:
                if is_unlocked:
                    st.caption("✅ खुला है")
                    unlocked_tests.append(t)
                else:
                    st.caption("जल्द खुलेगा")

    if active_exam:
        st.markdown("---")
        c1, c2 = st.columns([3, 1])
        with c1:
            st.markdown(f"### 📖 लाइव टेस्ट: {active_exam['title']}")
        with c2:
            if st.button("🛑 बंद करें", key=f"cl_{class_key}"):
                del st.session_state[f"active_exam_{class_key}"]
                st.session_state["last_submit_time"] = datetime.now()
                st.rerun()
        active_paper_path = os.path.join("test_papers", class_key, active_exam["paper"])
        if os.path.exists(active_paper_path):
            render_live_exam_screen(active_paper_path, active_exam["duration_mins"], active_exam["title"])

    st.markdown("---")
    st.subheader("📤 अपनी उत्तर पुस्तिका (Answer Copy) चेक करवाएं")
    student_name = st.text_input("अपना नाम लिखें:", placeholder="उदाहरण: राहुल कुमार", key=f"nm_{class_key}")
    test_options = [t["title"] for t in unlocked_tests] if unlocked_tests else [t["title"] for t in tests]
    chosen_test_title = st.selectbox("किस टेस्ट की कॉपी अपलोड कर रहे हैं?", test_options, key=f"ts_{class_key}")
    selected_test_obj = next(t for t in tests if t["title"] == chosen_test_title)

    uploaded_files = st.file_uploader(
        "अपनी कॉपी के सभी पेज (फोटो या PDF) चुनें:",
        type=["jpg", "jpeg", "png", "webp", "heic", "pdf"],
        accept_multiple_files=True,
        key=f"up_{class_key}"
    )

    if uploaded_files:
        st.success(f"📎 कुल {len(uploaded_files)} फाइलें चुनी गई हैं!")

    if st.button("🚀 AI से कॉपी सबमिट व चेक करें", type="primary", use_container_width=True, key=f"btn_{class_key}"):
        if not student_name.strip():
            st.error("⚠️ कृपया पहले ऊपर अपना नाम लिखें।")
        elif not uploaded_files:
            st.error("⚠️ कृपया पहले अपनी कॉपी की फोटो या PDF चुनें।")
        elif not api_key:
            st.error("⚠️ कृपया Gemini API Key सेट करें।")
        elif not MODULES_READY:
            st.warning("⏳ `checker_engine.py` या `pdf_maker.py` फाइल नहीं मिली।")
        else:
            ms_path = os.path.join("marking_schemes", class_key, selected_test_obj["ms"])
            if not os.path.exists(ms_path):
                st.error(f"मार्किंग स्कीम `{ms_path}` नहीं मिली। कृपया इसे अपलोड करें।")
            else:
                with st.spinner("AI टीचर कॉपी चेक कर रहा है, हरे टिक/लाल गोले और सलूशन PDF बना रहा है..."):
                    try:
                        eval_data = evaluate_student_copy(uploaded_files, ms_path, api_key, class_label, selected_subject)
                        pdf_bytes = generate_checked_pdf(eval_data, student_name, selected_test_obj["title"])
                        if f"active_exam_{class_key}" in st.session_state:
                            del st.session_state[f"active_exam_{class_key}"]
                        st.session_state["last_submit_time"] = datetime.now()
                        st.success("🎉 कॉपी चेक हो गई है!")
                        st.download_button("📥 Checked Copy + Solutions PDF डाउनलोड करें", pdf_bytes, f"{student_name}_Checked.pdf", "application/pdf", key=f"dl_{class_key}")
                    except Exception as e:
                        st.error(f"त्रुटि: {str(e)}")

with tab9:
    render_class_portal("Class_9", "Class 9th")

with tab10:
    render_class_portal("Class_10", "Class 10th")
