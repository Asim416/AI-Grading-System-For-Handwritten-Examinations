import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "database")))
# NOW you can import local modules
import json
from groq import Groq
from supabase import create_client, Client
from dotenv import load_dotenv

# Import DBManager from the database folder
from db_manager import DBManager

load_dotenv()
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_ROLE = os.getenv("SUPABASE_KEY")
supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE)
from llm_config import get_llm_client

client, MODEL_NAME = get_llm_client()


# ==============================
# TEXT CLEANER CLASS
# ==============================

class TextCleaner:
    """
    Cleans OCR-extracted student answers using an LLM.
    Output is STRICT Markdown for downstream grading.
    """

    def __init__(self, subject_domain: str):
        self.subject = subject_domain

    def clean_text(self, raw_text: str, question_text: str = "") -> str:
        """
        Input: raw OCR text
        Output: cleaned student answer in MARKDOWN
        """

        prompt = f"""
You are a STRICT academic text cleaner for handwritten exam answer sheets in **{self.subject}**.

Your task is ONLY to clean the student's answer text and return it in **Markdown format**.
This output will be consumed by an automated grading system.

--------------------------------------------
NON-NEGOTIABLE RULES
--------------------------------------------

1. REMOVE:
   - Question text written by the student
   - Headings like "Q1", "Question:", "Answer:"
   - Roll numbers, names, page numbers
   - OCR noise, duplicated lines, broken words

2. PRESERVE EXACTLY:
   - Student's original wording
   - Incorrect facts or logic (DO NOT FIX)
   - Paragraph boundaries
   - Line breaks that reflect meaning

3. MARKDOWN RULES:
   - Use plain paragraphs
   - Use line breaks
   - Use bullet points ONLY if the student used bullets
   - DO NOT add headings, titles, bold, italics, or code blocks

4. ABSOLUTELY DO NOT:
   - Improve clarity
   - Rewrite sentences
   - Correct grammar or spelling
   - Add missing content
   - Explain anything

--------------------------------------------
QUESTION (REFERENCE ONLY â€“ DO NOT COPY):
{question_text}

RAW OCR TEXT:
{raw_text}

--------------------------------------------
OUTPUT:
Return ONLY the cleaned student answer in valid Markdown.
"""

        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )

        cleaned_markdown = response.choices[0].message.content.strip()

        return cleaned_markdown


# ==============================
# TEST RUN
# ==============================

if __name__ == "__main__":
    with open("exam_clean_segmented.json", "r", encoding="utf-8") as f:
        ocr_data = json.load(f)
    student_roll = ocr_data["student_info"]["roll_number"]

    answers = []

    for page in ocr_data["pages"].values():
        for qno, qdata in page["questions"].items():
            answers.append({
                "question_no": qno,
                "raw_text": qdata["content"]["text"]
            })

    cleaner = TextCleaner(subject_domain="Big Data Analytics")
    db = DBManager(SUPABASE_URL, SUPABASE_SERVICE_ROLE)


    for ans in answers:
        cleaned = cleaner.clean_text(
            raw_text=ans["raw_text"],
            question_text=f"Question {ans['question_no']}"
        )

        db.save_student_answer(
            roll=student_roll,
            qno=ans["question_no"],
            raw_text=ans["raw_text"],
            cleaned_text=cleaned
        )
        # Now print inside the loop so every answer is shown
        print(f"Results for {ans['question_no']}:")
        print(cleaned)
        print("-" * 30)