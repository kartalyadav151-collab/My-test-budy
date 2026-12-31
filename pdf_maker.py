import io
import os
import re
import math
import random
from PIL import Image, ImageDraw
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib import colors

def _draw_hand_green_tick(draw, box, img_w, img_h):
    """सही उत्तर पर हाथ से बनाए हुए जैसा हरा कर्व टिक (Hand-drawn Curve Tick) लगाता है"""
    ymin, xmin, ymax, xmax = box
    # बॉक्स के दाईं तरफ या केंद्र के पास टिक की पोज़िशन तय करें
    cx = int(((xmin + xmax) / 2.0 / 1000.0) * img_w)
    cy = int(((ymin + ymax) / 2.0 / 1000.0) * img_h)
    
    # पेज के साइज के हिसाब से टिक का आकार
    scale = max(28, int(img_w * 0.045))
    
    # हाथ के हल्के झुकाव (Natural Curve) के लिए पॉइंट्स
    p1 = (cx - int(scale * 0.5), cy)
    p2 = (cx - int(scale * 0.1), cy + int(scale * 0.45))
    p3 = (cx + int(scale * 0.9), cy - int(scale * 0.75))
    
    # कर्व पॉइंट्स जनरेट करें ताकि लाइन सीधी डंडी जैसी न दिखे
    curve_points = []
    # पहला छोटा स्ट्रोक (नीचे की ओर हल्का कर्व)
    for t in [i / 10.0 for i in range(11)]:
        x = (1 - t) * p1[0] + t * p2[0]
        y = (1 - t) * p1[1] + t * p2[1] + math.sin(t * math.pi) * (scale * 0.08)
        curve_points.append((x, y))
        
    # दूसरा लंबा स्ट्रोक (ऊपर की ओर प्राकृतिक कर्व)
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
    
    # 0 से 385 डिग्री तक गोला घुमाएं ताकि सिरे हाथ के पेन जैसे ओवरलैप हों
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
    """LaTeX फॉर्मूले (जैसे छत वाला रूट या बटा) को असली किताब जैसी PNG इमेज में बदलता है"""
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
            img = Image.open("temp_diag.png").convert("RGB")
            return img
    except Exception:
        plt.close("all")
    return None

def _draw_wrapped_text(c, text, x, y, max_width, font_name="Helvetica", font_size=10, line_height=14, color=colors.black):
    """लंबी लाइनों को बॉक्स के अंदर अपने आप मोड़कर (Wrap करके) लिखता है"""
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
    """
    हर पेज के ऊपर चेक की हुई कॉपी (Green Tick + Red Circle) और
    ठीक उसी पेज के नीचे Reason + LaTeX Solution + Diagram का बॉक्स बनाकर PDF तैयार करता है।
    """
    pdf_buffer = io.BytesIO()
    c = canvas.Canvas(pdf_buffer, pagesize=A4)
    page_w, page_h = A4  # 595 x 842 points
    margin = 30
    usable_w = page_w - 2 * margin
    
    for page_item in evaluation_data:
        p_num = page_item["page_number"]
        pil_img = page_item["image"].copy()
        eval_info = page_item["evaluation"]
        
        img_w, img_h = pil_img.size
        draw = ImageDraw.Draw(pil_img)
        
        # 1. कॉपी पर हाथ जैसे हरे कर्व टिक लगाएं
        for tick in eval_info.get("green_ticks", []):
            box = tick.get("box_2d")
            if box and len(box) == 4:
                _draw_hand_green_tick(draw, box, img_w, img_h)
                
        # 2. कॉपी पर हाथ जैसे लाल कर्व गोले लगाएं
        for circle in eval_info.get("red_circles", []):
            box = circle.get("box_2d")
            if box and len(box) == 4:
                _draw_hand_red_circle(draw, box, img_w, img_h)
                
        # ऊपर का हेडर बार
        c.setFillColor(colors.HexColor("#1e3c72"))
        c.rect(margin, page_h - 38, usable_w, 24, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 10)
        marks_str = eval_info.get("page_marks_awarded", "")
        c.drawString(margin + 10, page_h - 30, f"Student: {student_name} | {test_title} | Page {p_num}")
        c.drawRightString(page_w - margin - 10, page_h - 30, f"Marks: {marks_str}")
        
        # स्टूडेंट की चेक की हुई कॉपी का फोटो (पेज के ऊपरी 55% हिस्से में)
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
        pil_img.save(img_byte_arr, format="JPEG", quality=88)
        img_byte_arr.seek(0)
        c.drawImage(ImageReader(img_byte_arr), img_x, img_y, width=disp_w, height=disp_h)
        c.setStrokeColor(colors.grey)
        c.rect(img_x, img_y, disp_w, disp_h, fill=0, stroke=1)
        
        # 3. ठीक उसी पेज के नीचे सलूशन और गलती के कारण (Reason) का बॉक्स
        cursor_y = img_y - 14
        mistakes = eval_info.get("mistakes_analysis", [])
        
        if not eval_info.get("has_mistakes") or not mistakes:
            # अगर पेज पर कोई गलती नहीं है
            c.setFillColor(colors.HexColor("#e8f5e9"))
            c.setStrokeColor(colors.HexColor("#2e7d32"))
            c.roundRect(margin, cursor_y - 36, usable_w, 34, 6, fill=1, stroke=1)
            c.setFillColor(colors.HexColor("#1b5e20"))
            c.setFont("Helvetica-Bold", 11)
            c.drawString(margin + 12, cursor_y - 23, "Excellent! Is page ke sabhi uttar CBSE Marking Scheme ke anusaar sahi hain.")
        else:
            # सलूशन बॉक्स का हेडर
            c.setFillColor(colors.HexColor("#ffebee"))
            c.setStrokeColor(colors.HexColor("#c62828"))
            c.rect(margin, cursor_y - 20, usable_w, 20, fill=1, stroke=1)
            c.setFillColor(colors.HexColor("#b71c1c"))
            c.setFont("Helvetica-Bold", 10)
            c.drawString(margin + 8, cursor_y - 14, f"AI Teacher Mistake Analysis & CBSE Step-by-Step Solution (Page {p_num})")
            cursor_y -= 28
            
            for m in mistakes:
                # अगर नीचे जगह कम बचे तो तुरंत नया सलूशन पेज जोड़ें
                if cursor_y < 110:
                    c.showPage()
                    cursor_y = page_h - 40
                    
                q_no = m.get("question_no", "Question")
                reason = m.get("student_misconception_reason", "")
                sol_text = m.get("cbse_step_solution", "")
                diag_code = m.get("diagram_code", "")
                
                # Reason (आपने ऐसा क्यों सोचा होगा)
                cursor_y = _draw_wrapped_text(
                    c,
                    f"[{q_no}] Kyu Galti Hui (Reason): {reason}",
                    margin + 6, cursor_y, usable_w - 12,
                    font_name="Helvetica-Bold", font_size=9.5, line_height=13,
                    color=colors.HexColor("#b71c1c")
                )
                cursor_y -= 3
                
                # Step-by-step Solution (LaTeX फॉर्मूलों को किताब जैसा इमेज बनाकर दिखाना)
                parts = re.split(r'(\$.*?\$)', sol_text)
                text_buffer = ""
                
                for part in parts:
                    if part.startswith("$") and part.endswith("$") and len(part) > 2:
                        # पहले बचा हुआ सादा टेक्स्ट लिखें
                        if text_buffer.strip():
                            cursor_y = _draw_wrapped_text(
                                c, text_buffer.strip(),
                                margin + 6, cursor_y, usable_w - 12,
                                font_name="Helvetica", font_size=9.5, line_height=13,
                                color=colors.HexColor("#1a237e")
                            )
                            text_buffer = ""
                            
                        # LaTeX फॉर्मूला रेंडर करें (छत वाला रूट, बटा आदि)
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
                    
                # अगर ट्रायंगल या साइंस डायग्राम हो तो उसे बनाएं और लगाएं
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
                    
                # दो सवालों के बीच हल्की विभाजन रेखा
                c.setStrokeColor(colors.lightgrey)
                c.line(margin + 6, cursor_y, page_w - margin - 6, cursor_y)
                cursor_y -= 10
                
        c.showPage()
        
    c.save()
    pdf_buffer.seek(0)
    return pdf_buffer.getvalue()
