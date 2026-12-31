import streamlit as st
import os
from datetime import datetime, date

# बैकएंड मॉड्यूल इम्पोर्ट (जिन्हें हम अगले 2 स्टेप्स में बनाएंगे)
try:
    from checker_engine import evaluate_student_copy
    from pdf_maker import generate_checked_pdf
    MODULES_READY = True
except ImportError:
    MODULES_READY = False

# पेज सेटिंग्स (मोबाइल और डेस्कटॉप दोनों के लिए रिस्पॉन्सिव)
st.set_page_config(
    page_title="CBSE AI Smart Test Portal",
    page_icon="📝",
    layout="centered"
)

# कस्टम CSS (साफ़ और सुंदर कार्ड डिज़ाइन के लिए)
st.markdown("""
    <style>
    .main-header {
        text-align: center;
        padding: 15px;
        background: linear-gradient(90deg, #1e3c72 0%, #2a5298 100%);
        color: white;
        border-radius: 12px;
        margin-bottom: 20px;
    }
    .test-card {
        background-color: #f8f9fa;
        padding: 15px;
        border-radius: 10px;
        border-left: 5px solid #2a5298;
        margin-bottom: 12px;
    }
    </style>
""", unsafe_allow_html=True)

# हेडर
st.markdown("""
    <div class="main-header">
        <h2>📝 CBSE AI Test & Copy Checking Portal</h2>
        <p style="margin:0; font-size:14px;">Class 9th & 10th | Step-by-Step Marking Scheme Evaluation</p>
    </div>
""", unsafe_allow_html=True)

# API Key सेटअप (Streamlit Secrets या साइडबार से)
api_key = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""
if not api_key:
    with st.sidebar:
        st.header("⚙️ Teacher / Admin Setup")
        api_key = st.text_input("Gemini API Key डालें:", type="password")
        st.info("एक बार API Key सेव करने के लिए Streamlit Cloud के 'Secrets' में GEMINI_API_KEY जोड़ें।")

# क्लास-वाइज़ और सब्जेक्ट-वाइज़ टेस्ट शेड्यूल डेटा
# नोट: आप यहाँ नई तारीख और PDF फाइल के नाम आसानी से जोड़ सकते हैं
TEST_SCHEDULE = {
    "Class_9": {
        "Science": [
            {"title": "Test 01: Matter in Our Surroundings", "date": "2026-12-25", "paper": "Science_Test_01.pdf", "ms": "Science_MS_01.pdf"},
            {"title": "Test 02: Tissues & Cell Structure", "date": "2027-01-05", "paper": "Science_Test_02.pdf", "ms": "Science_MS_02.pdf"},
        ],
        "Mathematics": [
            {"title": "Test 01: Number Systems & Polynomials", "date": "2026-12-28", "paper": "Maths_Test_01.pdf", "ms": "Maths_MS_01.pdf"},
        ],
        "Social Science": [
            {"title": "Test 01: French Revolution", "date": "2026-12-30", "paper": "SST_Test_01.pdf", "ms": "SST_MS_01.pdf"},
        ],
        "English": [
            {"title": "Test 01: Reading & Beehive Ch 1-2", "date": "2026-12-31", "paper": "English_Test_01.pdf", "ms": "English_MS_01.pdf"},
        ]
    },
    "Class_10": {
        "Science": [
            {"title": "Test 01: Chemical Reactions & Acids", "date": "2026-12-26", "paper": "Science_Test_01.pdf", "ms": "Science_MS_01.pdf"},
            {"title": "Test 02: Life Processes & Light", "date": "2027-01-04", "paper": "Science_Test_02.pdf", "ms": "Science_MS_02.pdf"},
        ],
        "Mathematics": [
            {"title": "Test 01: Real Numbers & Quadratic Eq.", "date": "2026-12-29", "paper": "Maths_Test_01.pdf", "ms": "Maths_MS_01.pdf"},
        ],
        "Social Science": [
            {"title": "Test 01: Nationalism in Europe", "date": "2026-12-31", "paper": "SST_Test_01.pdf", "ms": "SST_MS_01.pdf"},
        ],
        "English": [
            {"title": "Test 01: First Flight & Grammar", "date": "2026-12-31", "paper": "English_Test_01.pdf", "ms": "English_MS_01.pdf"},
        ]
    }
}

# 1. Class 9th और Class 10th स्लाइड (Tabs)
tab9, tab10 = st.tabs(["📘 Class 9th", "📗 Class 10th"])

def render_class_portal(class_key, class_label):
    st.subheader(f"{class_label} - विषय (Subject) चुनें")
    subjects = list(TEST_SCHEDULE[class_key].keys())
    selected_subject = st.selectbox(
        "अपना विषय चुनें:",
        subjects,
        key=f"sub_{class_key}"
    )
    
    st.markdown("---")
    tests = TEST_SCHEDULE[class_key][selected_subject]
    today = date.today()
    
    unlocked_tests = []
    
    for idx, t in enumerate(tests):
        test_date = datetime.strptime(t["date"], "%Y-%m-%d").date()
        is_unlocked = today >= test_date
        
        st.markdown(f"""
            <div class="test-card">
                <b>{t['title']}</b><br>
                <span style="font-size:13px; color:#555;">📅 तारीख: {t['date']}</span>
            </div>
        """, unsafe_allow_html=True)
        
        col1, col2 = st.columns([1, 1])
        paper_path = os.path.join("test_papers", class_key, t["paper"])
        
        with col1:
            if is_unlocked:
                if os.path.exists(paper_path):
                    with open(paper_path, "rb") as f:
                        st.download_button(
                            label="📄 टेस्ट पेपर डाउनलोड करें",
                            data=f,
                            file_name=t["paper"],
                            mime="application/pdf",
                            key=f"dl_{class_key}_{selected_subject}_{idx}"
                        )
                else:
                    st.warning(f"⚠️ फोल्डर में `{t['paper']}` अपलोड करें")
            else:
                st.button("🔒 Locked (तारीख बाकी है)", disabled=True, key=f"lk_{class_key}_{selected_subject}_{idx}")
        
        with col2:
            if is_unlocked:
                st.success("✅ कॉपी अपलोड के लिए खुला है")
                unlocked_tests.append(t)
            else:
                st.info("निर्धारित तिथि पर खुलेगा")

    # 2. उत्तर पुस्तिका (8-20 पेज फोटो या PDF) अपलोड करने का सेक्शन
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
            st.info(f"📎 कुल {len(uploaded_files)} फाइलें चुनी गई हैं। (कृपया सुनिश्चित करें कि पेज क्रम में हों)")
            
            if st.button("🚀 AI से कॉपी चेक करें (Green Tick + Red Circle + Solution PDF)", key=f"btn_{class_key}"):
                if not student_name.strip():
                    st.error("कृपया पहले अपना नाम लिखें।")
                elif not api_key:
                    st.error("कृपया Gemini API Key सेट करें।")
                elif not MODULES_READY:
                    st.warning("⏳ अभी `checker_engine.py` और `pdf_maker.py` फाइलें GitHub में जोड़नी बाकी हैं!")
                else:
                    ms_path = os.path.join("marking_schemes", class_key, selected_test_obj["ms"])
                    if not os.path.exists(ms_path):
                        st.error(f"मार्किंग स्कीम फाइल `{ms_path}` नहीं मिली। कृपया इसे अपलोड करें।")
                    else:
                        with st.spinner("AI टीचर हर पेज की जाँच कर रहा है, हाथ जैसे टिक/गोले लगा रहा है और गलतियों के नीचे सलूशन लिख रहा है... (30-60 सेकंड लग सकते हैं)"):
                            try:
                                # पेज-बाय-पेज इवैल्यूएशन
                                evaluation_data = evaluate_student_copy(
                                    uploaded_files=uploaded_files,
                                    ms_pdf_path=ms_path,
                                    api_key=api_key,
                                    class_name=class_label,
                                    subject_name=selected_subject
                                )
                                
                                # हाथ जैसे कर्व टिक/गोले और हर पेज के नीचे सलूशन बॉक्स के साथ PDF बनाना
                                final_pdf_bytes = generate_checked_pdf(
                                    evaluation_data=evaluation_data,
                                    student_name=student_name,
                                    test_title=selected_test_obj["title"]
                                )
                                
                                st.success("🎉 आपकी कॉपी पूरी तरह चेक हो गई है!")
                                st.download_button(
                                    label="📥 Checked Copy + Solutions PDF डाउनलोड करें",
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
