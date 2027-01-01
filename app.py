import streamlit as st
import streamlit.components.v1 as components
import os
import io
import re
import json
import math
import base64
from datetime import datetime, date, timedelta
import fitz  # PyMuPDF
from PIL import Image, ImageDraw
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib import colors
from google import genai
from google.genai import types

# पेज कॉन्फ़िगरेशन
st.set_page_config(
    page_title="CBSE AI Smart Test Portal",
    page_icon="📝",
    layout="centered"
)

# कस्टम CSS (मोबाइल और डेस्कटॉप के लिए साफ़ UI)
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
        <p style="margin:0; font-size:13px;">Class 9th & 10th | 21 Tests Per Subject | Live Timer + AI Book-Style Solutions</p>
    </div>
""", unsafe_allow_html=True)

# settings.json से सेटिंग्स लोड करना
def load_settings():
    default_settings = {
        "retest_cooldown_minutes": 30,
        "Class_9": {
            "Science": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 180},
            "Mathematics": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 180},
            "Social Science": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 180},
            "English": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 180},
        },
        "Class_10": {
            "Science": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 180},
            "Mathematics": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 180},
            "Social Science": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 180},
            "English": {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 180},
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

# API Key और टीचर कंट्रोल पैनल
api_key = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""
with st.sidebar:
    st.header("⚙️ Teacher Control Panel")
    if not api_key:
        api_key = st.text_input("Gemini API Key डालें:", type="password")
    admin_pass = st.text_input("Admin Password:", type="password")
    if admin_pass == "Kartal@2027":
        st.success("Admin Mode चालू")
        new_cd = st.number_input(
            "रीटेस्ट इंतज़ार (मिनट):",
            min_value=0,
            max_value=180,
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
    sub_cfg = CONFIG.get(class_key, {}).get(subject_name, {"start_date": "2026-12-31", "gap_days": 2, "duration_mins": 180})
    prefix = SUBJECT_PREFIXES[subject_name]
    base_date = datetime.strptime(sub_cfg["start_date"], "%Y-%m-%d").date()
    gap_days = sub_cfg.get("gap_days", 2)
    duration_mins = sub_cfg.get("duration_mins", 180)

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
    """सीधे इसी वेबसाइट के पेज पर ऊपर चिपका रहने वाला Countdown Timer और 1 सेकंड में खुलने वाला पेपर"""
    doc = fitz.open(paper_path)
    pages_html = ""
    for i in range(len(doc)):
        pix = doc.load_page(i).get_pixmap(dpi=130)
        b64_img = base64.b64encode(pix.tobytes("png")).decode("utf-8")
        pages_html += f'<img src="data:image/png;base64,{b64_img}" style="width:100%; margin-bottom:12px; background:white; box-shadow:0 2px 6px rgba(0,0,0,0.4);" />'

    exam_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            body {{ margin: 0; padding: 0; font-family: Arial, sans-serif; background-color: #525659; }}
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
                text-align: center; border: 2px solid #2a5298; border-radius: 8px;
            }}
        </style>
    </head>
    <body>
        <div class="sticky-timer-bar">
            <span style="font-size:13px; font-weight:bold;">⏱️ {test_title}</span>
            <span class="timer-text" id="countdown">00:00:00</span>
        </div>
        <div id="pdf-container">
            {pages_html}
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
        </script>
    </body>
    </html>
    """
    components.html(exam_html, height=640, scrolling=False)

# ==============================================================================
# भाग 1: भारी (10MB-20MB+) फोटो और PDF को ऑटो-कम्प्रेस व पेज-इमेज में बदलने वाला इंजन
# ==============================================================================
def _optimize_image_for_ai(pil_img, max_dim=1600):
    """बड़ी MB वाली मोबाइल फोटो को बिना लिखावट खराब किए तेज़ प्रोसेसिंग के लिए ऑप्टिमाइज़ करता है"""
    w, h = pil_img.size
    if max(w, h) > max_dim:
        scale = max_dim / float(max(w, h))
        new_w = int(w * scale)
        new_h = int(h * scale)
        pil_img = pil_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    return pil_img

def _files_to_page_images(uploaded_files):
    """कितनी भी बड़ी MB की फोटो या PDF को एक-एक साफ़ पेज की इमेज में बदलता है"""
    page_images = []
    for file in uploaded_files:
        file.seek(0)
        file_bytes = file.read()
        file_name = file.name.lower()

        if file_name.endswith(".pdf"):
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                pix = page.get_pixmap(dpi=140)
                img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
                page_images.append(_optimize_image_for_ai(img))
        else:
            img = Image.open(io.BytesIO(file_bytes)).convert("RGB")
            page_images.append(_optimize_image_for_ai(img))
    return page_images

def evaluate_student_copy(uploaded_files, ms_pdf_path, api_key, class_name, subject_name):
    """हर पेज को CBSE मार्किंग स्कीम से मिलाकर चेक करता है और टिक/गोले + LaTeX सलूशन निकालता है"""
    client = genai.Client(api_key=api_key)
    ms_file = client.files.upload(file=ms_pdf_path)
    student_pages = _files_to_page_images(uploaded_files)
    results_per_page = []

    system_instruction = f"""
    You are a strict, supportive CBSE {class_name} {subject_name} Board Examiner.
    Compare the student's handwritten answer sheet page against the provided CBSE Marking Scheme PDF.

    CRITICAL RULES FOR OUTPUT:
    1. Return ONLY valid JSON matching the exact schema requested.
    2. Identify every correct step/answer on this page and give its normalized bounding box [ymin, xmin, ymax, xmax] (0 to 1000 scale) for placing a green hand-drawn tick.
    3. Identify every wrong step, wrong formula, missing unit, or wrong diagram/reaction part and give its normalized bounding box [ymin, xmin, ymax, xmax] (0 to 1000 scale) for drawing a red hand-drawn circle around the mistake.
    4. If there are mistakes on this page, explain clearly in simple Hindi/Hinglish:
       - "student_misconception_reason": Why the student likely thought this way (their exact misconception or silly mistake).
       - "cbse_step_solution": Step-by-step correct CBSE Marking Scheme solution. Wrap ALL math/science formulas, roots, powers, trigonometry, fractions, and chemical reactions in clean LaTeX delimiters like $...$ (for example: $\sqrt{{b^2 - 4ac}}$, $\sin^2\theta + \cos^2\theta = 1$, $\frac{{-b \pm \sqrt{{D}}}}{{2a}}$, $2H_2 + O_2 \rightarrow 2H_2O$). Use double backslashes inside JSON strings.
    5. If the solution needs a geometry diagram (like a triangle, circle, graph, or ray diagram), provide clean, self-contained Python `matplotlib` code in "diagram_code" that saves the figure to 'temp_diag.png' (using plt.savefig('temp_diag.png', bbox_inches='tight', dpi=150) and plt.close()). Otherwise leave "diagram_code" empty "".
    """

    prompt = """
    Evaluate this student answer sheet page using the attached CBSE Marking Scheme.
    Output JSON in this exact structure:
    {
      "has_mistakes": true,
      "page_marks_awarded": "3/5",
      "green_ticks": [
        {"box_2d": [100, 100, 200, 400], "label": "correct"}
      ],
      "red_circles": [
        {"box_2d": [300, 100, 400, 500], "label": "mistake"}
      ],
      "mistakes_analysis": [
        {
          "question_no": "Q1",
          "student_misconception_reason": "आपने यहाँ क्या गलत सोचा होगा (Reason)",
          "cbse_step_solution": "सही स्टेप-बाय-स्टेप उत्तर with $LaTeX$ formulas",
          "diagram_code": ""
        }
      ]
    }
    """

    progress_bar = st.progress(0)
    total_pages = len(student_pages)

    for idx, page_img in enumerate(student_pages):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[ms_file, page_img, prompt],
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    temperature=0.2
                )
            )
            page_json = json.loads(response.text)
        except Exception as e:
            page_json = {
                "has_mistakes": False,
                "page_marks_awarded": "Checked",
                "green_ticks": [],
                "red_circles": [],
                "mistakes_analysis": [],
                "error_note": str(e)
            }

        results_per_page.append({
            "page_number": idx + 1,
            "image": page_img,
            "evaluation": page_json
        })
        progress_bar.progress((idx + 1) / total_pages)

    try:
        client.files.delete(name=ms_file.name)
    except Exception:
        pass

    return results_per_page

# ==============================================================================
# भाग 2: हाथ जैसे हरे कर्व टिक, लाल कर्व गोले और किताब जैसे LaTeX PDF बनाने वाला इंजन
# ==============================================================================
def _draw_hand_green_tick(draw, box, img_w, img_h):
    """सही उत्तर पर हाथ से बनाए हुए जैसा हरा कर्व टिक लगाता है"""
    ymin, xmin, ymax, xmax = box
    cx = int(((xmin + xmax) / 2.0 / 1000.0) * img_w)
    cy = int(((ymin + ymax) / 2.0 / 1000.0) * img_h)
    scale = max(28, int(img_w * 0.045))

    p1 = (cx - int(scale * 0.5), cy)
    p2 = (cx - int(scale * 0.1), cy + int(scale * 0.45))
    p3 = (cx + int(scale * 0.9), cy - int(scale * 0.75))

    curve_points = []
    for t in [i / 10.0 for i in range(11)]:
        x = (1 - t) * p1[0] + t * p2[0]
        y = (1 - t) * p1[1] + t * p2[1] + math.sin(t * math.pi) * (scale * 0.08)
        curve_points.append((x, y))

    for t in [i / 15.0 for i in range(1, 16)]:
        x = (1 - t) * p2[0] + t * p3[0]
        y = (1 - t) * p2[1] + t * p3[1] + math.sin(t * math.pi) * (scale * 0.14)
        curve_points.append((x, y))

    stroke_width = max(4, int(img_w * 0.005))
    draw.line(curve_points, fill=(16, 155, 55), width=stroke_width, joint="curve")

def _draw_hand_red_circle(draw, box, img_w, img_h):
    """गलत हिस्से के चारों ओर हाथ से बनाए हुए जैसा लाल कर्व गोला बनाता है"""
    ymin, xmin, ymax, xmax = box
    x1 = int((xmin / 1000.0) * img_w) - 12
    y1 = int((ymin / 1000.0) * img_h) - 10
    x2 = int((xmax / 1000.0) * img_w) + 12
    y2 = int((ymax / 1000.0) * img_h) + 10

    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0
    rx = max(25, (x2 - x1) / 2.0)
    ry = max(18, (y2 - y1) / 2.0)

    points = []
    steps = 45
    for i in range(steps + 1):
        angle = (i / steps) * (2.15 * math.pi)
        wobble = 1.0 + 0.04 * math.sin(angle * 3)
        px = cx + rx * wobble * math.cos(angle)
        py = cy + ry * wobble * math.sin(angle)
        points.append((px, py))

    stroke_width = max(4, int(img_w * 0.0045))
    draw.line(points, fill=(220, 30, 30), width=stroke_width, joint="curve")

def _render_latex_formula_img(latex_str):
    """LaTeX फॉर्मूले (छत वाला रूट, sin^2, बटा आदि) को असली किताब जैसी PNG इमेज में बदलता है"""
    try:
        clean_tex = latex_str.strip()
        if not clean_tex.startswith("$"):
            clean_tex = f"${clean_tex}$"

        fig = plt.figure(figsize=(6, 0.8), dpi=220)
        fig.patch.set_alpha(0.0)
        plt.text(0.02, 0.5, clean_tex, fontsize=13, color="#111111", va="center", ha="left")
        plt.axis("off")

        buf = io.BytesIO()
        plt.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.06, transparent=True)
        plt.close(fig)
        buf.seek(0)
        return Image.open(buf)
    except Exception:
        plt.close("all")
        return None

def _execute_diagram_code(code_str):
    """AI द्वारा दिए गए ट्रायंगल/ग्राफ़/साइंस डायग्राम कोड को चलाकर इमेज बनाता है"""
    if not code_str or not code_str.strip():
        return None
    try:
        if os.path.exists("temp_diag.png"):
            os.remove("temp_diag.png")
        exec_globals = {"plt": plt}
        exec(code_str, exec_globals)
        plt.close("all")
        if os.path.exists("temp_diag.png"):
            return Image.open("temp_diag.png").convert("RGB")
    except Exception:
        plt.close("all")
    return None

def _draw_wrapped_text(c, text, x, y, max_width, font_name="Helvetica", font_size=10, line_height=14, color=colors.black):
    """लंबी लाइनों को बॉक्स के अंदर अपने आप मोड़कर लिखता है"""
    c.setFont(font_name, font_size)
    c.setFillColor(color)
    words = text.split(" ")
    current_line = ""

    for word in words:
        test_line = f"{current_line} {word}".strip()
        if c.stringWidth(test_line, font_name, font_size) <= max_width:
            current_line = test_line
        else:
            c.drawString(x, y, current_line)
            y -= line_height
            current_line = word
    if current_line:
        c.drawString(x, y, current_line)
        y -= line_height
    return y

def generate_checked_pdf(evaluation_data, student_name, test_title):
    """हर पेज के ऊपर चेक की हुई कॉपी और ठीक उसी पेज के नीचे सलूशन बॉक्स बनाकर PDF तैयार करता है"""
    pdf_buffer = io.BytesIO()
    c = canvas.Canvas(pdf_buffer, pagesize=A4)
    page_w, page_h = A4
    margin = 30
    usable_w = page_w - 2 * margin

    for page_item in evaluation_data:
        p_num = page_item["page_number"]
        pil_img = page_item["image"].copy()
        eval_info = page_item["evaluation"]

        img_w, img_h = pil_img.size
        draw = ImageDraw.Draw(pil_img)

        for tick in eval_info.get("green_ticks", []):
            box = tick.get("box_2d")
            if box and len(box) == 4:
                _draw_hand_green_tick(draw, box, img_w, img_h)

        for circle in eval_info.get("red_circles", []):
            box = circle.get("box_2d")
            if box and len(box) == 4:
                _draw_hand_red_circle(draw, box, img_w, img_h)

        # हेडर बार (Marks सहित)
        c.setFillColor(colors.HexColor("#1e3c72"))
        c.rect(margin, page_h - 38, usable_w, 24, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 10)
        marks_str = eval_info.get("page_marks_awarded", "")
        c.drawString(margin + 10, page_h - 30, f"Student: {student_name} | {test_title} | Page {p_num}")
        c.drawRightString(page_w - margin - 10, page_h - 30, f"Marks: {marks_str}")

        # चेक की हुई कॉपी का फोटो
        max_img_h = page_h * 0.54
        aspect = img_h / float(img_w)
        disp_w = usable_w
        disp_h = disp_w * aspect
        if disp_h > max_img_h:
            disp_h = max_img_h
            disp_w = disp_h / aspect

        img_x = margin + (usable_w - disp_w) / 2.0
        img_y = page_h - 45 - disp_h

        img_byte_arr = io.BytesIO()
        pil_img.save(img_byte_arr, format="JPEG", quality=85)
        img_byte_arr.seek(0)
        c.drawImage(ImageReader(img_byte_arr), img_x, img_y, width=disp_w, height=disp_h)
        c.setStrokeColor(colors.grey)
        c.rect(img_x, img_y, disp_w, disp_h, fill=0, stroke=1)

        # ठीक उसी पेज के नीचे सलूशन बॉक्स
        cursor_y = img_y - 14
        mistakes = eval_info.get("mistakes_analysis", [])

        if not eval_info.get("has_mistakes") or not mistakes:
            c.setFillColor(colors.HexColor("#e8f5e9"))
            c.setStrokeColor(colors.HexColor("#2e7d32"))
            c.roundRect(margin, cursor_y - 36, usable_w, 34, 6, fill=1, stroke=1)
            c.setFillColor(colors.HexColor("#1b5e20"))
            c.setFont("Helvetica-Bold", 11)
            c.drawString(margin + 12, cursor_y - 23, "Excellent! Is page ke sabhi uttar CBSE Marking Scheme ke anusaar sahi hain.")
        else:
            c.setFillColor(colors.HexColor("#ffebee"))
            c.setStrokeColor(colors.HexColor("#c62828"))
            c.rect(margin, cursor_y - 20, usable_w, 20, fill=1, stroke=1)
            c.setFillColor(colors.HexColor("#b71c1c"))
            c.setFont("Helvetica-Bold", 10)
            c.drawString(margin + 8, cursor_y - 14, f"AI Teacher Mistake Analysis & CBSE Step-by-Step Solution (Page {p_num})")
            cursor_y -= 28

            for m in mistakes:
                if cursor_y < 110:
                    c.showPage()
                    cursor_y = page_h - 40

                q_no = m.get("question_no", "Question")
                reason = m.get("student_misconception_reason", "")
                sol_text = m.get("cbse_step_solution", "")
                diag_code = m.get("diagram_code", "")

                cursor_y = _draw_wrapped_text(
                    c,
                    f"[{q_no}] Kyu Galti Hui (Reason): {reason}",
                    margin + 6, cursor_y, usable_w - 12,
                    font_name="Helvetica-Bold", font_size=9.5, line_height=13,
                    color=colors.HexColor("#b71c1c")
                )
                cursor_y -= 3

                parts = re.split(r'(\$.*?\$)', sol_text)
                text_buffer = ""

                for part in parts:
                    if part.startswith("$") and part.endswith("$") and len(part) > 2:
                        if text_buffer.strip():
                            cursor_y = _draw_wrapped_text(
                                c, text_buffer.strip(),
                                margin + 6, cursor_y, usable_w - 12,
                                font_name="Helvetica", font_size=9.5, line_height=13,
                                color=colors.HexColor("#1a237e")
                            )
                            text_buffer = ""

                        formula_img = _render_latex_formula_img(part)
                        if formula_img:
                            fw, fh = formula_img.size
                            f_disp_h = 22
                            f_disp_w = min(usable_w - 20, (fw / float(fh)) * f_disp_h)
                            if cursor_y - f_disp_h < 40:
                                c.showPage()
                                cursor_y = page_h - 40
                            f_buf = io.BytesIO()
                            formula_img.save(f_buf, format="PNG")
                            f_buf.seek(0)
                            c.drawImage(ImageReader(f_buf), margin + 14, cursor_y - f_disp_h + 6, width=f_disp_w, height=f_disp_h, mask="auto")
                            cursor_y -= (f_disp_h + 4)
                        else:
                            text_buffer += f" {part.strip('$')} "
                    else:
                        text_buffer += part

                if text_buffer.strip():
                    cursor_y = _draw_wrapped_text(
                        c, f"Sahi Solution: {text_buffer.strip()}",
                        margin + 6, cursor_y, usable_w - 12,
                        font_name="Helvetica", font_size=9.5, line_height=13,
                        color=colors.HexColor("#0d47a1")
                    )

                diag_img = _execute_diagram_code(diag_code)
                if diag_img:
                    dw, dh = diag_img.size
                    d_disp_h = 95
                    d_disp_w = min(usable_w * 0.6, (dw / float(dh)) * d_disp_h)
                    if cursor_y - d_disp_h < 40:
                        c.showPage()
                        cursor_y = page_h - 40
                    d_buf = io.BytesIO()
                    diag_img.save(d_buf, format="JPEG", quality=90)
                    d_buf.seek(0)
                    c.drawImage(ImageReader(d_buf), margin + 12, cursor_y - d_disp_h, width=d_disp_w, height=d_disp_h)
                    cursor_y -= (d_disp_h + 8)

                c.setStrokeColor(colors.lightgrey)
                c.line(margin + 6, cursor_y, page_w - margin - 6, cursor_y)
                cursor_y -= 10

        c.showPage()

    c.save()
    pdf_buffer.seek(0)
    return pdf_buffer.getvalue()

# ==============================================================================
# भाग 3: वेबसाइट यूज़र इंटरफ़ेस (Class 9/10 स्लाइड, 21 टेस्ट और अपलोड सिस्टम)
# ==============================================================================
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
        "अपनी कॉपी के सभी पेज (10MB-20MB+ बड़ी फोटो या PDF भी चलेगी) चुनें:",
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
        else:
            ms_path = os.path.join("marking_schemes", class_key, selected_test_obj["ms"])
            if not os.path.exists(ms_path):
                st.error(f"मार्किंग स्कीम `{ms_path}` नहीं मिली। कृपया इसे अपलोड करें।")
            else:
                with st.spinner("AI टीचर हर पेज की जाँच कर रहा है, हाथ जैसे टिक/गोले लगा रहा है और छत वाले LaTeX फॉर्मूलों के साथ सलूशन बना रहा है..."):
                    try:
                        eval_data = evaluate_student_copy(uploaded_files, ms_path, api_key, class_label, selected_subject)
                        pdf_bytes = generate_checked_pdf(eval_data, student_name, selected_test_obj["title"])
                        if f"active_exam_{class_key}" in st.session_state:
                            del st.session_state[f"active_exam_{class_key}"]
                        st.session_state["last_submit_time"] = datetime.now()
                        st.success("🎉 कॉपी चेक हो गई है!")
                        st.download_button(
                            "📥 Checked Copy + Solutions PDF डाउनलोड करें",
                            pdf_bytes,
                            f"{student_name.replace(' ', '_')}_Checked.pdf",
                            "application/pdf",
                            key=f"dl_{class_key}"
                        )
                    except Exception as e:
                        st.error(f"त्रुटि: {str(e)}")

with tab9:
    render_class_portal("Class_9", "Class 9th")

with tab10:
    render_class_portal("Class_10", "Class 10th")
