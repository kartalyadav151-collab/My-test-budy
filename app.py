import streamlit as st
import streamlit.components.v1 as components
import os
import json
import base64
from datetime import datetime, date, timedelta

# बैकएंड मॉड्यूल इम्पोर्ट
try:
    from checker_engine import evaluate_student_copy
    from pdf_maker import generate_checked_pdf
    MODULES_READY = True
except ImportError:
    MODULES_READY = False

st.set_page_config(
    page_title="CBSE AI Smart Test Portal",
    page_icon="📝",
    layout="centered"
)

# कस्टम CSS
st.markdown("""
    <style>
    .main-header {
        text-align: center;
        padding: 15px;
        background: linear-gradient(90deg, #1e3c72 0%, #2a5298 100%);
        color: white;
        border-radius: 12px;
        margin-bottom: 18px;
    }
    .test-card {
        background-color: #f8f9fa;
        padding: 12px 15px;
        border-radius: 10px;
        border-left: 5px solid #2a5298;
        margin-bottom: 8px;
    }
    .cooldown-box {
        background-color: #fff3cd;
        border: 1px solid #ffeeba;
        color: #856404;
        padding: 12px;
        border-radius: 8px;
        margin-bottom: 15px;
        font-weight: bold;
        text-align: center;
    }
    </style>
""", unsafe_allow_html=True)

st.markdown("""
    <div class="main-header">
        <h2>📝 CBSE AI Test & Copy Checking Portal</h2>
        <p style="margin:0; font-size:13px;">Class 9th & 10th | 21 Tests Per Subject | Live Timer + AI Solutions</p>
    </div>
""", unsafe_allow_html=True)

# settings.json से डिफ़ॉल्ट सेटिंग्स लोड करना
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

# API Key और टीचर कंट्रोल पैनल (साइडबार में)
api_key = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""
with st.sidebar:
    st.header("⚙️ Teacher Control Panel")
    if not api_key:
        api_key = st.text_input("Gemini API Key डालें:", type="password")
    
    admin_pass = st.text_input("Admin Password (समय बदलने के लिए):", type="password")
    if admin_pass == "Kartal@2027":
        st.success("Admin Mode चालू")
        new_cd = st.number_input(
            "रीटेस्ट इंतज़ार समय (मिनटों में):",
            min_value=0, max_value=180,
            value=int(st.session_state["custom_cooldown"]),
            step=5
        )
        if st.button("समय अपडेट करें"):
            st.session_state["custom_cooldown"] = new_cd
            st.success(f"अब इंतज़ार समय {new_cd} मिनट कर दिया गया है!")

COOLDOWN_MINS = st.session_state["custom_cooldown"]

SUBJECT_PREFIXES = {
    "Science": "Science",
    "Mathematics": "Maths",
    "Social Science": "SST",
    "English": "English"
}

def build_21_tests(class_key, subject_name):
    sub_cfg = CONFIG[class_key][subject_name]
    prefix = SUBJECT_PREFIXES[subject_name]
    base_date = datetime.strptime(sub_cfg["start_date"], "%Y-%m-%d").date()
    gap_days = sub_cfg["gap_days"]
    duration_mins = sub_cfg["duration_mins"]
    
    test_list = []
    for i in range(1, 22):
        num_str = f"{i:02d}"
        t_date = base_date + timedelta(days=(i - 1) * gap_days)
        test_list.append({
            "title": f"{prefix} - Test {num_str}",
            "date": t_date.strftime("%Y-%m-%d"),
            "duration_mins": duration_mins,
            "paper": f"{prefix}_Test_{num_str}.pdf",
            "ms": f"{prefix}_MS.pdf"
        })
    return test_list

def render_live_exam_screen(paper_path, duration_mins, test_title):
    """सीधे इसी वेबसाइट के पेज पर ऊपर चिपका रहने वाला Countdown Timer और नीचे PDF खोलता है"""
    with open(paper_path, "rb") as f:
        base64_pdf = base64.b64encode(f.read()).decode("utf-8")

    exam_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <script src="https://cloudflare.com"></script>
        <style>
            body {{ margin: 0; padding: 0; font-family: Arial, sans-serif; background-color: #eef2f5; }}
            .sticky-timer-bar {{
                position: fixed; top: 0; left: 0; width: 100%;
                background: linear-gradient(90deg, #b71c1c, #d32f2f);
                color: white; padding: 10px 15px; box-sizing: border-box;
                display: flex; justify-content: space-between; align-items: center;
                z-index: 9999; box-shadow: 0 3px 8px rgba(0,0,0,0.35);
            }}
            .timer-text {{
                font-size: 18px; font-weight: bold; letter-spacing: 1px;
                background: rgba(0,0,0,0.3); padding: 4px 10px; border-radius: 6px;
            }}
            #pdf-container {{
                margin-top: 52px; height: 570px; overflow-y: auto; padding: 10px;
                text-align: center; border: 2px solid #2a5298; border-radius: 8px; background: #525659;
            }}
            canvas {{
                max-width: 100%; height: auto !important; margin-bottom: 12px;
                box-shadow: 0 2px 6px rgba(0,0,0,0.45); background: white;
            }}
        </style>
    </head>
    <body>
        <div class="sticky-timer-bar">
            <span style="font-size:13px; font-weight:bold;">⏱️ {test_title}</span>
            <span class="timer-text" id="countdown">00:00:00</span>
        </div>
        <div id="pdf-container">
            <p id="loading-msg" style="color:white; margin-top:40px;">📄 प्रश्न पत्र लोड हो रहा है...</p>
        </div>
        <script>
            let totalSeconds = {duration_mins} * 60;
            const timerEl = document.getElementById('countdown');
            function updateTimer() {{
                if (totalSeconds <= 0) {{
                    timerEl.innerHTML = "⏰ TIME UP!";
                    timerEl.style.background = "#000";
                    return;
                }}
                let hrs = Math.floor(totalSeconds / 3600);
                let mins = Math.floor((totalSeconds % 3600) / 60);
                let secs = totalSeconds % 60;
                timerEl.innerHTML =
                    String(hrs).padStart(2, '0') + ":" +
                    String(mins).padStart(2, '0') + ":" +
                    String(secs).padStart(2, '0');
                totalSeconds--;
            }}
            updateTimer();
            setInterval(updateTimer, 1000);

            const pdfData = atob("{base64_pdf}");
            const pdfjsLib = window['pdfjs-dist/build/pdf'];
            pdfjsLib.GlobalWorkerOptions.workerSrc = 'https://cloudflare.com';
            pdfjsLib.getDocument({{data: pdfData}}).promise.then(function(pdf) {{
                document.getElementById('loading-msg').style.display = 'none';
                const container = document.getElementById('pdf-container');
                for (let pageNum = 1; pageNum <= pdf.numPages; pageNum++) {{
                    pdf.getPage(pageNum).then(function(page) {{
                        const viewport = page.getViewport({{scale: 1.6}});
                        const canvas = document.createElement('canvas');
                        const context = canvas.getContext('2d');
                        canvas.height = viewport.height;
                        canvas.width = viewport.width;
                        container.appendChild(canvas);
                        page.render({{canvasContext: context, viewport: viewport}});
                    }});
                }}
            }});
        </script>
    </body>
    </html>
    """
    components.html(exam_html, height=640, scrolling=False)
def check_cooldown():
    last_submit = st.session_state.get("last_submit_time")
    if last_submit and COOLDOWN_MINS > 0:
        elapsed = datetime.now() - last_submit
        wait_period = timedelta(minutes=COOLDOWN_MINS)
        if elapsed < wait_period:
            remaining = wait_period - elapsed
            rem_mins = remaining.seconds // 60
            rem_secs = remaining.seconds % 60
            return True, f"{rem_mins} मिनट {rem_secs} सेकंड"
    return False, ""

tab9, tab10 = st.tabs(["📘 Class 9th", "📗 Class 10th"])

def render_class_portal(class_key, class_label):
    is_in_cooldown, time_left_str = check_cooldown()
    if is_in_cooldown:
        st.markdown(f"""
            <div class="cooldown-box">
                ⏳ आपने अभी एक टेस्ट पूरा/सबमिट किया है। नया टेस्ट शुरू करने के लिए कृपया <b>{time_left_str}</b> इंतज़ार करें।
            </div>
        """, unsafe_allow_html=True)

    st.subheader(f"{class_label} - विषय (Subject) चुनें")
    subjects = list(SUBJECT_PREFIXES.keys())
    selected_subject = st.selectbox("अपना विषय चुनें:", subjects, key=f"sub_{class_key}")
    
    tests = build_21_tests(class_key, selected_subject)
    today = date.today()
    unlocked_tests = []
    active_exam = st.session_state.get(f"active_exam_{class_key}")

    st.markdown(f"**📚 {selected_subject} के कुल {len(tests)} टेस्ट की सूची:**")
    
    with st.expander("📋 सभी 21 टेस्ट की लिस्ट खोलें / बंद करें", expanded=True):
        for idx, t in enumerate(tests):
            test_date = datetime.strptime(t["date"], "%Y-%m-%d").date()
            is_unlocked = today >= test_date
            paper_path = os.path.join("test_papers", class_key, t["paper"])
            
            st.markdown(f"""
                <div class="test-card">
                    <b>{t['title']}</b> &nbsp;|&nbsp;
                    <span style="font-size:12px; color:#555;">📅 तारीख: {t['date']} | ⏱️ {t['duration_mins']} मिनट</span>
                </div>
            """, unsafe_allow_html=True)
            
            col1, col2 = st.columns([1, 1])
            with col1:
                if is_unlocked:
                    if os.path.exists(paper_path):
                        btn_disabled = (active_exam is not None) or is_in_cooldown
                        if st.button("▶️ टेस्ट शुरू करें", disabled=btn_disabled, key=f"start_{class_key}_{selected_subject}_{idx}"):
                            st.session_state[f"active_exam_{class_key}"] = t
                            st.rerun()
                    else:
                        st.caption(f"⚠️ `{t['paper']}` अपलोड करें")
                else:
                    st.button("🔒 Locked (तारीख बाकी है)", disabled=True, key=f"lk_{class_key}_{selected_subject}_{idx}")
            
            with col2:
                if is_unlocked:
                    st.caption("✅ कॉपी अपलोड के लिए खुला है")
                    unlocked_tests.append(t)
                else:
                    st.caption("निर्धारित तिथि पर खुलेगा")

    if active_exam:
        st.markdown("---")
        col_title, col_close = st.columns([3, 1])
        with col_title:
            st.markdown(f"### 📖 लाइव टेस्ट: {active_exam['title']}")
        with col_close:
            if st.button("🛑 टेस्ट समाप्त करें", key=f"close_{class_key}"):
                del st.session_state[f"active_exam_{class_key}"]
                st.session_state["last_submit_time"] = datetime.now()
                st.rerun()
                
        active_paper_path = os.path.join("test_papers", class_key, active_exam["paper"])
        if os.path.exists(active_paper_path):
            render_live_exam_screen(active_paper_path, active_exam["duration_mins"], active_exam["title"])

    if unlocked_tests:
        st.markdown("---")
        st.subheader("📤 अपनी उत्तर पुस्तिका (Answer Copy) चेक करवाएं")
        
        student_name = st.text_input("अपना नाम लिखें:", placeholder="उदाहरण: राहुल कुमार", key=f"name_{class_key}")
        
        default_idx = 0
        if active_exam and active_exam["title"] in [t["title"] for t in unlocked_tests]:
            default_idx = [t["title"] for t in unlocked_tests].index(active_exam["title"])
            
        chosen_test_title = st.selectbox(
            "किस टेस्ट की कॉपी अपलोड कर रहे हैं?",
            [t["title"] for t in unlocked_tests],
            index=default_idx,
            key=f"test_sel_{class_key}"
        )
        selected_test_obj = next(t for t in unlocked_tests if t["title"] == chosen_test_title)
        
        uploaded_files = st.file_uploader(
            "अपनी कॉपी के सभी पेज (1, 2, 8, 20 या 40 जितने भी पेज हों - फोटो या PDF) चुनें:",
            type=["jpg", "jpeg", "png", "webp", "heic", "pdf"],
            accept_multiple_files=True,
            key=f"up_{class_key}"
        )
        
        if uploaded_files:
            st.info(f"📎 कुल {len(uploaded_files)} फाइलें चुनी गई हैं।")
            if st.button("🚀 AI से कॉपी सबमिट व चेक करें", key=f"btn_{class_key}"):
                if not student_name.strip():
                    st.error("कृपया पहले अपना नाम लिखें।")
                elif not api_key:
                    st.error("कृपया Gemini API Key सेट करें।")
                elif not MODULES_READY:
                    st.warning("⏳ कृपया सुनिश्चित करें कि `checker_engine.py` और `pdf_maker.py` दोनों GitHub पर हैं।")
                else:
                    ms_path = os.path.join("marking_schemes", class_key, selected_test_obj["ms"])
                    if not os.path.exists(ms_path):
                        st.error(f"मार्किंग स्कीम फाइल `{ms_path}` नहीं मिली। कृपया इसे अपलोड करें।")
                    else:
                        with st.spinner("AI टीचर हर पेज की जाँच कर रहा है, हाथ जैसे टिक/गोले लगा रहा है और छत वाले LaTeX फॉर्मूलों के साथ सलूशन बना रहा है..."):
                            try:
                                evaluation_data = evaluate_student_copy(
                                    uploaded_files=uploaded_files,
                                    ms_pdf_path=ms_path,
                                    api_key=api_key,
                                    class_name=class_label,
                                    subject_name=selected_subject
                                )
                                final_pdf_bytes = generate_checked_pdf(
                                    evaluation_data=evaluation_data,
                                    student_name=student_name,
                                    test_title=selected_test_obj["title"]
                                )
                                
                                if f"active_exam_{class_key}" in st.session_state:
                                    del st.session_state[f"active_exam_{class_key}"]
                                st.session_state["last_submit_time"] = datetime.now()
                                
                                st.success(f"🎉 कॉपी चेक हो गई है! अब अगला टेस्ट {COOLDOWN_MINS} मिनट बाद ही शुरू होगा।")
                                st.download_button(
                                    label="📥 Checked Copy + Book-Style Solutions PDF डाउनलोड करें",
                                    data=final_pdf_bytes,
                                    file_name=f"{student_name.replace(' ', '_')}_Checked_Copy.pdf",
                                    mime="application/pdf",
                                    key=f"res_{class_key}"
                                )
                            except Exception as e:
                                st.error(f"चेकिंग के दौरान त्रुटि हुई: {str(e)}")

with tab9:
    render_class_portal("Class_9", "Class 9th")

with tab10:
    render_class_portal("Class_10", "Class 10th")
