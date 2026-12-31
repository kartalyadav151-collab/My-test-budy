import streamlit as st
import streamlit.components.v1 as components
import os
import base64
from datetime import datetime, date, timedelta

# बैकएंड मॉड्यूल इम्पोर्ट (जो छत वाले LaTeX रूट, sin^2, हरे कर्व टिक, लाल गोले और डायग्राम बनाते हैं)
try:
    from checker_engine import evaluate_student_copy
    from pdf_maker import generate_checked_pdf
    MODULES_READY = True
except ImportError:
    MODULES_READY = False

# पेज सेटिंग्स
st.set_page_config(
    page_title="CBSE AI Smart Test Portal",
    page_icon="📝",
    layout="centered"
)

# कस्टम CSS (मोबाइल और डेस्कटॉप पर सुंदर और साफ दिखने के लिए)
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
    </style>
""", unsafe_allow_html=True)

# हेडर
st.markdown("""
    <div class="main-header">
        <h2>📝 CBSE AI Test & Copy Checking Portal</h2>
        <p style="margin:0; font-size:13px;">Class 9th & 10th | 21 Tests Per Subject | Live Timer + AI Book-Style Solutions</p>
    </div>
""", unsafe_allow_html=True)

# API Key सेटअप
api_key = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""
if not api_key:
    with st.sidebar:
        st.header("⚙️ Teacher / Admin Setup")
        api_key = st.text_input("Gemini API Key डालें:", type="password")

# चारों विषयों के लिए 21-21 टेस्ट का शेड्यूल तैयार करने वाला फंक्शन
def build_21_tests(subject_prefix, start_date_str="2026-12-31", gap_days=3, duration_mins=90):
    base_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
    test_list = []
    for i in range(1, 22):  # 1 से 21 तक पूरे 21 टेस्ट
        num_str = f"{i:02d}"
        t_date = base_date + timedelta(days=(i - 1) * gap_days)
        test_list.append({
            "title": f"{subject_prefix} - Test {num_str}",
            "date": t_date.strftime("%Y-%m-%d"),
            "duration_mins": duration_mins,
            "paper": f"{subject_prefix}_Test_{num_str}.pdf",
            "ms": f"{subject_prefix}_MS_{num_str}.pdf"
        })
    return test_list

# Class 9th और Class 10th के चारों विषयों के 21-21 टेस्ट
TEST_SCHEDULE = {
    "Class_9": {
        "Science": build_21_tests("Science", "2026-12-31", gap_days=2, duration_mins=90),
        "Mathematics": build_21_tests("Maths", "2026-12-31", gap_days=2, duration_mins=90),
        "Social Science": build_21_tests("SST", "2026-12-31", gap_days=2, duration_mins=90),
        "English": build_21_tests("English", "2026-12-31", gap_days=2, duration_mins=90),
    },
    "Class_10": {
        "Science": build_21_tests("Science", "2026-12-31", gap_days=2, duration_mins=90),
        "Mathematics": build_21_tests("Maths", "2026-12-31", gap_days=2, duration_mins=90),
        "Social Science": build_21_tests("SST", "2026-12-31", gap_days=2, duration_mins=90),
        "English": build_21_tests("English", "2026-12-31", gap_days=2, duration_mins=90),
    }
}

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
            body {{
                margin: 0;
                padding: 0;
                font-family: Arial, sans-serif;
                background-color: #eef2f5;
            }}
            /* PDF के ठीक ऊपर चिपका रहने वाला टाइमर */
            .sticky-timer-bar {{
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                background: linear-gradient(90deg, #b71c1c, #d32f2f);
                color: white;
                padding: 10px 15px;
                box-sizing: border-box;
                display: flex;
                justify-content: space-between;
                align-items: center;
                z-index: 9999;
                box-shadow: 0 3px 8px rgba(0,0,0,0.35);
            }}
            .timer-text {{
                font-size: 18px;
                font-weight: bold;
                letter-spacing: 1px;
                background: rgba(0,0,0,0.3);
                padding: 4px 10px;
                border-radius: 6px;
            }}
            /* इसी स्क्रीन पर PDF पेज स्क्रॉल करने का बॉक्स */
            #pdf-container {{
                margin-top: 52px;
                height: 570px;
                overflow-y: auto;
                padding: 10px;
                text-align: center;
                border: 2px solid #2a5298;
                border-radius: 8px;
                background: #525659;
            }}
            canvas {{
                max-width: 100%;
                height: auto !important;
                margin-bottom: 12px;
                box-shadow: 0 2px 6px rgba(0,0,0,0.45);
                background: white;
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
            // 1. उल्टी गिनती (Countdown Timer)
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

            // 2. बिना बाहर जाए इसी स्क्रीन पर PDF खोलना
            const pdfData = atob("{base64_pdf}");
            const pdfjsLib = window['pdfjs-dist/build/pdf'];
            pdfjsLib.GlobalWorkerOptions.workerSrc = 'https://cloudflare.com';

            pdfjsLib.getDocument({{data: pdfData}}).promise.then(function(pdf) {{
                document.getElementById('loading-msg').style.display = 'none';
                const container = document.getElementById('pdf-container');
                for (let pageNum = 1; pageNum <= pdf.numPages; pageNum++) {{
                    pdf.getPage(pageNum).then(function(page) {{
                        const scale = 1.6;
                        const viewport = page.getViewport({{scale: scale}});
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

# ऊपर Class 9th और Class 10th की स्लाइड (Tabs)
tab9, tab10 = st.tabs(["📘 Class 9th", "📗 Class 10th"])

def render_class_portal(class_key, class_label):
    st.subheader(f"{class_label} - विषय (Subject) चुनें")
    subjects = list(TEST_SCHEDULE[class_key].keys())
    selected_subject = st.selectbox("अपना विषय चुनें:", subjects, key=f"sub_{class_key}")
    
    tests = TEST_SCHEDULE[class_key][selected_subject]
    today = date.today()
    unlocked_tests = []

    # 21 टेस्ट में से चुनने या लिस्ट देखने के लिए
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
                        if st.button("▶️ टेस्ट शुरू करें (Timer + PDF)", key=f"start_{class_key}_{selected_subject}_{idx}"):
                            st.session_state[f"active_exam_{class_key}"] = t
                    else:
                        st.caption(f"⚠️ फोल्डर में `{t['paper']}` अपलोड करें")
                else:
                    st.button("🔒 Locked (तारीख बाकी है)", disabled=True, key=f"lk_{class_key}_{selected_subject}_{idx}")
            
            with col2:
                if is_unlocked:
                    st.caption("✅ कॉपी अपलोड के लिए खुला है")
                    unlocked_tests.append(t)
                else:
                    st.caption("निर्धारित तिथि पर खुलेगा")

    # यदि स्टूडेंट ने "टेस्ट शुरू करें" दबाया है, तो सीधे इसी पेज पर टाइमर और PDF खोलें
    active_exam = st.session_state.get(f"active_exam_{class_key}")
    if active_exam:
        st.markdown("---")
        col_title, col_close = st.columns([3, 1])
        with col_title:
            st.markdown(f"### 📖 लाइव टेस्ट: {active_exam['title']}")
        with col_close:
            if st.button("❌ पेपर बंद करें", key=f"close_{class_key}"):
                del st.session_state[f"active_exam_{class_key}"]
                st.rerun()
                
        active_paper_path = os.path.join("test_papers", class_key, active_exam["paper"])
        if os.path.exists(active_paper_path):
            render_live_exam_screen(active_paper_path, active_exam["duration_mins"], active_exam["title"])

    # उत्तर पुस्तिका (8-20 पेज फोटो या PDF) अपलोड करने का सेक्शन
    if unlocked_tests:
        st.markdown("---")
        st.subheader("📤 अपनी उत्तर पुस्तिका (Answer Copy) चेक करवाएं")
        
        student_name = st.text_input("अपना नाम लिखें:", placeholder="उदाहरण: राहुल कुमार", key=f"name_{class_key}")
        chosen_test_title = st.selectbox(
            "किस टेस्ट की कॉपी अपलोड कर रहे हैं?",
            [t["title"] for t in unlocked_tests],
            key=f"test_sel_{class_key}"
        )
        selected_test_obj = next(t for t in unlocked_tests if t["title"] == chosen_test_title)
        
        uploaded_files = st.file_uploader(
            "अपनी कॉपी के सभी पेज (8 से 20 पेज तक की फोटो या एक PDF) चुनें:",
            type=["jpg", "jpeg", "png", "pdf"],
            accept_multiple_files=True,
            key=f"up_{class_key}"
        )
        
        if uploaded_files:
            st.info(f"📎 कुल {len(uploaded_files)} फाइलें चुनी गई हैं।")
            if st.button("🚀 AI से कॉपी चेक करें (Green Tick + Red Circle + Book-Style Solution PDF)", key=f"btn_{class_key}"):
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
                                st.success("🎉 आपकी कॉपी पूरी तरह चेक हो गई है!")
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
