import os
import sys
import json
import tempfile
import fitz  # PyMuPDF
import re    
from groq import Groq
from typing import Dict, List, Optional
# 1. Import dotenv to securely load the key
from dotenv import load_dotenv
load_dotenv(override=True)
# Add database path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "database")))
from db_manager import DBManager

# PDF extraction libraries
import requests

# ============================================
# CONFIGURATION
# ============================================

# Replace with your actual Groq API Key
GROQ_API_KEY =os.getenv("GROQ_KEY")
# Grab the OCR key dynamically from .env instead of hardcoding
DOCSTRANGE_KEY = os.getenv("OCR_API_KEY")
# ============================================
# PDF TEXT PROCESSOR
# ============================================
#print(f"🔑 OCR API KEY IN USE: {CONFIG['OCR_API_KEY'][:15] if CONFIG.get('OCR_API_KEY') else 'MISSING'}")
class PDFTextProcessor:
    """Extract text from PDF - PyMuPDF splits pages, DocStrange Cloud API (direct HTTP) does OCR"""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.api_url = "https://extraction-api.nanonets.com/api/v1/extract/sync"

    def extract_pages_individually(self, pdf_path: str) -> List[Dict]:
        print(f"ðŸ“„ Extracting PDF: {pdf_path}")
        pages_data = []

        # Use PyMuPDF to split into pages, DocStrange to extract text
        doc = fitz.open(pdf_path)

        with tempfile.TemporaryDirectory() as temp_dir:
            for page_num in range(len(doc)):
                # Convert page to image
                pix = doc[page_num].get_pixmap(dpi=300)
                img_path = os.path.join(temp_dir, f"page_{page_num + 1}.png")
                pix.save(img_path)

                print(f"  â³ Page {page_num + 1}/{len(doc)}...", end=' ')

                # Extract text via direct DocStrange/Nanonets Cloud API call
                raw_markdown = self._extract_via_api(img_path)
                page_text = self._clean_text(raw_markdown)

                pages_data.append({
                    'page_number': page_num + 1,
                    'raw_text': page_text,
                    'char_count': len(page_text)
                })
                print(f"âœ“ {len(page_text)} chars")

        doc.close()
        return pages_data


    def _extract_via_api(self, file_path: str) -> str:
        """
        Sends an image file directly to the DocStrange/Nanonets Cloud API
        and returns the extracted markdown text. Bypasses the buggy
        docstrange Python library entirely.
        """
        headers = {"Authorization": f"Bearer {self.api_key}"}
        data = {"output_format": "markdown"}

        try:
            with open(file_path, "rb") as f:
                files = {"file": f}
                response = requests.post(
                    self.api_url, headers=headers, data=data, files=files, timeout=120
                )

            if response.status_code == 200:
                json_response = response.json()
                return json_response.get("result", {}).get("markdown", {}).get("content", "")
            else:
                print(f"\nâŒ OCR API Error {response.status_code}: {response.text}")
                return ""

        except Exception as e:
            print(f"\nâŒ OCR API Request Failed: {e}")
            return ""
        

    def _clean_text(self, text: str) -> str:
        if not text:
            return ""

        # Remove metadata tags
        for tag in ['page_number', 'watermark', 'signature']:
            text = re.sub(f'<{tag}>.*?</{tag}>', '', text)
            text = re.sub(f'&lt;{tag}&gt;.*?&lt;/{tag}&gt;', '', text)

        # Standardize whitespace
        lines = [re.sub(r'\s+', ' ', line).strip() for line in text.split('\n') if line.strip()]
        return '\n'.join(lines)


# ============================================
# LLM SEGMENTATION PROCESSOR
# ============================================

class GroqLLMProcessor:
    """Uses the configured LLM (DeepSeek via OpenRouter, or Groq/Llama) to segment and identify student info"""

    def __init__(self, api_key: str):
        from llm_config import get_llm_client
        self.client, self.model = get_llm_client()
        
    def process_full_text(self, combined_text: str) -> Dict:
        """Sends full OCR text to LLM for structured extraction"""
        
        prompt = f"""
        You are an expert OCR Post-Processor for academic exams.

        INPUT DATA:
        The following is raw, messy text extracted from a handwritten student exam.
        It may span MULTIPLE PAGES. It contains a Name, a Roll Number (e.g., 22FA-066-CS), and answers to questions.
        Questions may have sub-parts labeled as a/b/c or i/ii/iii.

        COMMON OCR ERRORS TO FIX:
        - "82" or "02" at the start of a line is often "Q2" or "Question 2"
        - "Aus:", "Ans:", "A." usually marks the start of an answer
        - "00p" usually means "OOP"
        CRITICAL MULTI-PAGE RULES:

        1. Students often start an answer on page 1 and CONTINUE writing on page 2.
        2. On page 2, they do NOT repeat the question number — they just keep writing.
        3. You MUST detect when text is a continuation of the previous question.
        4. MERGE all continuation text into the SAME question entry.
        5. Signs that text is a continuation (NOT a new question):
        - No question number at the start
        - Text flows naturally from the previous answer
        - Starts mid-sentence or with connecting words
        - Page boundary marker appears between the text
        6. NEVER create a separate entry for continuation text.
        7. ALWAYS merge continuation text into the previous question's answer_text.
        YOUR TASK:
        1. Identify the Student Name and Roll Number.
        2. Identify every question and its answer.
        3. IMPORTANT: If a question has sub-parts (a, b, c or i, ii, iii), treat EACH sub-part as a SEPARATE entry.
           - Use question_no as the parent number (e.g. 1, 2)
           - Use part_label for the sub-part letter/numeral (e.g. "a", "b", "i", "ii")
           - If there are no sub-parts, leave part_label as null
        4. If a question number is missing but implied, infer it.
        5. NEVER truncate or cut off answer text — include the COMPLETE answer
        6. Return a strictly valid JSON object.

        RAW TEXT: (may span multiple pages, page breaks marked by blank lines):
        -----------------------
        {combined_text}
        -----------------------

        OUTPUT JSON FORMAT:
        {{
            "student_info": {{
                "name": "Extracted Name or null",
                "roll_number": "Extracted Roll Number or null"
            }},
            "extracted_questions": [
                {{
                    "question_no": "1",
                    "part_label": null,
                    "answer_text": "Full answer if no sub-parts also including ALL continuation text from page 2, 3 etc..."
                }},
                {{
                    "question_no": "2",
                    "part_label": "a",
                    "answer_text": "Full Answer to part a including any continuation..."
                }},
                {{
                    "question_no": "2",
                    "part_label": "b",
                    "answer_text": "Full Answer to part b including any continuation..."
                }}
            ]
        }}

        RETURN ONLY THE JSON. NO MARKDOWN. NO EXPLANATION.
        """

        try:
            chat_completion = self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are a JSON-only API. You output valid JSON and nothing else."},
                    {"role": "user", "content": prompt}
                ],
                model=self.model,
                temperature=0.1, 
             #  max_tokens=4000,
                response_format={"type": "json_object"}
            )
            
            response_content = chat_completion.choices[0].message.content
            return json.loads(response_content)

        except Exception as e:
            print(f"âŒ LLM Processing Error: {e}")
            return {
                "student_info": {"name": None, "roll_number": None},
                "extracted_questions": []
            }


# ============================================
# MAIN PIPELINE
# ============================================

class CleanPDFSegmentationPipeline:
    """Orchestrates PDF Extraction -> LLM Segmentation -> Legacy Format Conversion"""

    def __init__(self, doc_api_key: str):
        self.pdf_processor = PDFTextProcessor(doc_api_key)
        self.llm_processor = GroqLLMProcessor(GROQ_API_KEY)

    def process_pdf(self, pdf_path: str, debug: bool = True) -> Dict:
        print("\n" + "="*70)
        print("ðŸ¤– LLM-POWERED PDF SEGMENTATION")
        print("="*70)

        # 1. EXTRACT RAW TEXT
        pages_data = self.pdf_processor.extract_pages_individually(pdf_path)
        if not pages_data:
            raise ValueError("Failed to extract pages")

        print(f"\nâœ“ Extracted {len(pages_data)} pages. Merging for LLM analysis...")

        # 2. MERGE TEXT FOR LLM
        #combined_text = "\n".join([p['raw_text'] for p in pages_data])
        combined_text = ""
        for p in pages_data:
            combined_text += f"\n\n--- PAGE {p['page_number']} ---\n\n"
            combined_text += p['raw_text']
        combined_text = combined_text.strip()
        print(f"📄 Combined text: {len(combined_text)} total chars across {len(pages_data)} pages")



        # 3. RUN INTELLIGENT SEGMENTATION
        print("ðŸ§  Sending text to Groq (Llama-3) for extraction...")
        llm_result = self.llm_processor.process_full_text(combined_text)
        
        # 4. RECONSTRUCT LEGACY JSON FORMAT
        final_json = self._reconstruct_legacy_format(original_pages_data=pages_data, llm_result=llm_result)

        print(f"\n{'='*70}")
        print(f"âœ… SEGMENTATION COMPLETE")
        print(f"{'='*70}")

        self.print_summary(final_json)
        return final_json

    def _reconstruct_legacy_format(self, original_pages_data, llm_result):
        final_output = {
            "student_info": llm_result.get("student_info", {"name": None, "roll_number": None}),
            "total_pages": len(original_pages_data),
            "pages": {},
            "answers": []
        }

        extracted_qs = llm_result.get("extracted_questions", [])

        for q in extracted_qs:
            q_num = str(q.get("question_no", ""))
            part = q.get("part_label")

            # Build a unique key: "1", "2a", "2b", "2i" etc
            if part:
                answer_key = f"{q_num}{part}"
            else:
                answer_key = q_num

            final_output["answers"].append({
                "question_no": q_num,
                "part_label": part,
                "answer_key": answer_key,
                "raw_text": q.get("answer_text", "")
            })

        # Populate pages dict
        questions_dict = {}
        for q in extracted_qs:
            q_num = str(q.get("question_no", ""))
            part = q.get("part_label")
            key = f"{q_num}{part}" if part else q_num
            if not key:
                continue
            questions_dict[key] = {
                "question_number": q_num,
                "part_label": part,
                "content": {"text": q.get("answer_text", "")}
            }

        final_output["pages"]["page_1"] = {
            "page_number": 1,
            "questions": questions_dict
        }

        for i in range(1, len(original_pages_data)):
            final_output["pages"][f"page_{i+1}"] = {
                "page_number": i + 1,
                "questions": {}
            }

        return final_output

    def save_results(self, result: Dict, output_path: str):
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"\nðŸ’¾ Saved to: {output_path}")

    def print_summary(self, result: Dict):
        info = result.get('student_info', {})
        print(f"\nðŸ‘¤ STUDENT: {info.get('name', 'Unknown')} | ROLL: {info.get('roll_number', 'Unknown')}")
        print(f"ðŸ“ QUESTIONS EXTRACTED: {len(result.get('answers', []))}")
        for ans in result.get('answers', []):
            print(f"   - Q{ans.get('question_no')}: {len(ans.get('raw_text', ''))} chars")


# ============================================
# MAIN EXECUTION
# ============================================

def process_single_pdf(pdf_path: str, api_key: str = None, output_file: str = None, debug: bool = True):
    if api_key is None:
        api_key = os.getenv("OCR_API_KEY")
    if output_file is None:
        base_name = os.path.splitext(os.path.basename(pdf_path))[0]
        output_file = f"{base_name}_clean_segmented.json"

    # Instantiate the NEW pipeline
    pipeline = CleanPDFSegmentationPipeline(api_key)
    result = pipeline.process_pdf(pdf_path, debug=debug)
    pipeline.save_results(result, output_file)

    return result


def save_full_json_to_db(result):
    db = DBManager(
        url=os.getenv("SUPABASE_URL"),
        service_key=os.getenv("SUPABASE_KEY")
    )

    roll = result["student_info"]["roll_number"]

    if not roll:
        print("âŒ CRITICAL: No roll number found in LLM output. Cannot save to DB.")
        return


    # 1. GET THE MAP of Question Numbers to IDs
    # e.g. {'1': 'uuid-123', '2': 'uuid-456'}
    q_map = db.get_question_id_map()
    
    if not q_map:
        print("⚠️ Warning: No questions found in DB. Answers will be saved without foreign keys.")

    # 2. SAVE ANSWERS WITH IDs
    answers = result.get("answers", [])
    print(f"💾 Saving {len(answers)} answers for Student: {roll}...")

    for ans in answers:
        q_num = str(ans.get("question_no", ""))
        text = ans.get("raw_text", "")
        
        # Look up the UUID for this question number
        q_id = q_map.get(q_num) 

        if q_id:
            db.save_student_answer(
                roll=roll, 
                qno=q_num, 
                raw_text=text, 
                cleaned_text=text,
                question_id=q_id  # ✅ Passing the Foreign Key
            )
        else:
            print(f"⚠️ Skipped Answer Q{q_num}: No matching Question ID found in DB.")

    print("✅ All answers saved successfully.")
    # Call your DB save logic here
    # db.save_raw_ocr_json(roll=roll, raw_json=result)
    # print("âœ… Full OCR JSON saved")


if __name__ == "__main__":
    target_pdf = "exam.pdf"
    if not os.path.exists(target_pdf):
        print(f"âŒ Error: {target_pdf} not found.")
    else:
        result = process_single_pdf(
            pdf_path=target_pdf,
            #api_key='c90d8cad-dbd7-11f0-bfc2-a66b6b70d72a',
            api_key=os.getenv("OCR_API_KEY"),
            debug=True
        )

        save_full_json_to_db(result)
        
        print("\n Processing complete! Check JSON file for clean page-by-page output.")