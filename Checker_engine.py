import os
import io
import json
import fitz  # PyMuPDF
from PIL import Image
from google import genai
from google.genai import types

def _files_to_page_images(uploaded_files):
    """अपलोड की गई फोटो (JPG/PNG) या PDF को एक-एक पेज की इमेज में बदलता है"""
    page_images = []
    for file in uploaded_files:
        file_bytes = file.read()
        file_name = file.name.lower()
        
        if file_name.endswith(".pdf"):
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                pix = page.get_pixmap(dpi=150)  # तेज़ और साफ रीडिंग के लिए 150 DPI
                img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
                page_images.append(img)
        else:
            img = Image.open(io.BytesIO(file_bytes)).convert("RGB")
            page_images.append(img)
    return page_images

def evaluate_student_copy(uploaded_files, ms_pdf_path, api_key, class_name, subject_name):
    """
    हर पेज को CBSE मार्किंग स्कीम के अनुसार चेक करता है और टिक/गोले के कोऑर्डिनेट्स
    तथा गलती के कारण + LaTeX सलूशन रिटर्न करता है।
    """
    client = genai.Client(api_key=api_key)
    
    # 1. मार्किंग स्कीम PDF अपलोड करें
    ms_file = client.files.upload(file=ms_pdf_path)
    
    # 2. स्टूडेंट की कॉपी के सभी पेज इमेज में बदलें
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
       - "reason": Why the student likely thought this way (their exact misconception or silly mistake).
       - "solution_steps": Step-by-step correct CBSE Marking Scheme solution. Wrap ALL math/science formulas, roots, fractions, powers, and chemical reactions in clean LaTeX delimiters like $...$ (for example: $\\sqrt{{b^2 - 4ac}}$, $\\frac{{-b \\pm \\sqrt{{D}}}}{{2a}}$, $2H_2 + O_2 \\rightarrow 2H_2O$). Use double backslashes inside JSON strings.
    5. If the solution needs a geometry diagram (like a triangle, circle, graph, or ray diagram), provide clean, self-contained Python `matplotlib` code in "diagram_code" that saves the figure to 'temp_diag.png' (using plt.savefig('temp_diag.png', bbox_inches='tight', dpi=150) and plt.close()). Otherwise leave "diagram_code" empty "".
    """

    prompt = """
    Evaluate this student answer sheet page using the attached CBSE Marking Scheme.
    Output JSON in this exact structure:
    {
      "has_mistakes": true or false,
      "page_marks_awarded": "e.g. 3/5",
      "green_ticks": [
        {"box_2d": [ymin, xmin, ymax, xmax], "label": "short note"}
      ],
      "red_circles": [
        {"box_2d": [ymin, xmin, ymax, xmax], "label": "short mistake tag"}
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
            # अगर किसी एक पेज में नेटवर्क या पार्सिंग एरर आए तो प्रोसेस रुके नहीं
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
        
    # क्लाउड से टेम्परेरी मार्किंग स्कीम फाइल हटाएं
    try:
        client.files.delete(name=ms_file.name)
    except Exception:
        pass
        
    return results_per_page
