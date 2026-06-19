import os
import sys
from datetime import datetime, timezone

# Add paths for imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "database")))

# Import your existing modules
from ocr_new import CleanPDFSegmentationPipeline
from text_cleaner import TextCleaner
from grading_worker import grade_single_student
from grading_engine import GradingEngine
from db_manager import DBManager
from google import genai

# ---------------------------
# GLOBAL CONFIGURATION
# ---------------------------
from dotenv import load_dotenv
load_dotenv()

CONFIG = {
    "SUPABASE_URL": os.getenv("SUPABASE_URL"),
    "SUPABASE_KEY": os.getenv("SUPABASE_KEY"),
    "GEMINI_KEY": os.getenv("GEMINI_KEY"),
    "OCR_API_KEY": os.getenv("OCR_API_KEY"),
    "SUBJECT": "Big Data Analytics"
}

def run_pipeline(pdf_path):
    print(f"\n🚀 STARTING PIPELINE FOR: {pdf_path}")
    
    # Initialize Managers
    db = DBManager(CONFIG["SUPABASE_URL"], CONFIG["SUPABASE_KEY"])
    cleaner = TextCleaner(subject_domain=CONFIG["SUBJECT"])
    grader = GradingEngine(CONFIG["GEMINI_KEY"])  # ✅ Added this to run the loop locally
    
    # --- PHASE 1: OCR EXTRACTION ---
    print("\n--- PHASE 1: OCR & SEGMENTATION ---")
    ocr_pipeline = CleanPDFSegmentationPipeline(CONFIG["OCR_API_KEY"])
    ocr_result = ocr_pipeline.process_pdf(pdf_path)
    
    roll = ocr_result["student_info"]["roll_number"]
    if not roll:
        print("❌ CRITICAL ERROR: Could not identify Student Roll Number. Stopping.")
        return

    print(f"✅ OCR complete for {roll}")

    # --- PHASE 2: TEXT CLEANING ---
    print("\n--- PHASE 2: LLM TEXT CLEANING ---")
    
    # ✅ FIX 1: Fetch the Question Map first
    q_map = db.get_question_id_map()

    for ans_unit in ocr_result['answers']:
        qno = str(ans_unit["question_no"])
        raw_text = ans_unit["raw_text"]
        
        print(f"  ✨ Cleaning Answer Q{qno}...")
        cleaned_text = cleaner.clean_text(raw_text=raw_text, question_text=f"Question {qno}")
        
        # ✅ FIX 2: Pass the Question ID (Foreign Key) to DB
        q_id = q_map.get(qno)
        
        db.save_student_answer(
            roll=roll,
            qno=qno,
            raw_text=raw_text,
            cleaned_text=cleaned_text,
            question_id=q_id  # <--- Essential for linking answer to question
        )
    print(f"✅ All answers cleaned and saved for {roll}")

    # --- PHASE 3: AUTOMATED GRADING ---
    print("\n--- PHASE 3: AUTOMATED GRADING ---")
    
    # ✅ FIX 3: Replaced 'grade_single_student' with the corrected loop
    # This prevents random shuffling by matching IDs strictly.
    
    questions = db.get_questions()
    # Sort questions by number to ensure clean logs
    questions.sort(key=lambda x: int(x['question_no']) if str(x['question_no']).isdigit() else x['question_no'])
    
    # Get answers as a dictionary: {'1': 'text', '2': 'text'}
    student_answers = db.get_student_answers_by_roll(roll)

    if not student_answers:
        print(f"⚠️ No answers found in DB for {roll}. Skipping grading.")
    else:
        for ans in student_answers:

            q_id = ans["question_id"]
            student_text = ans["cleaned_text"]

            question = db.get_question_by_id(q_id)

            if not question:
                print(f"⚠️ Question ID {q_id} not found. Skipping.")
                continue

            print(f"   ⚡ Grading Question {question['question_no']}...")

            rubric = db.get_rubric(question["id"])
            model_answer = db.get_model_answer(question["question_no"])

            result = grader.grade_answer(
                question_text=question["question_text"],
                model_answer=model_answer,
                student_answer=student_text,
                rubric=rubric,
                max_marks=question["max_marks"]
            )

            db.save_grade(
                student_roll=roll,
                question_no=question["question_no"],
                marks_awarded=result["total_marks"],
                max_marks=question["max_marks"],
                feedback=result["feedback"],
                auto_graded=True
            )

            print(f"      ✅ Saved: {result['total_marks']}/{question['max_marks']}")
    
    # --- PHASE 4: OFFICIAL DATABASE SUMMARY ---
    print("\n--- PHASE 4: FETCHING OFFICIAL RESULTS ---")
    records = db.get_student_score_summary(roll)
    
    if records:
        total_awarded = sum(r.get('marks_awarded', 0) for r in records)
        total_max = sum(r.get('max_marks', 0) for r in records)
        
        print("\n" + "═"*50)
        print(f"       📊 FINAL DB SUMMARY: {roll}")
        print("═"*50)
        for row in records:
            print(f" Q{row['question_no']}: {row['marks_awarded']} / {row['max_marks']}")
        
        print("-" * 50)
        percentage = (total_awarded / total_max * 100) if total_max > 0 else 0
        print(f" TOTAL SCORE: {total_awarded} / {total_max} ({percentage:.1f}%)")
        print("═"*50 + "\n")
    else:
        print(f"⚠️ Warning: No grading records found in DB for {roll}")

    print(f"🎉 PIPELINE FINISHED SUCCESSFULLY FOR {roll}")

if __name__ == "__main__":
    target_pdf = "exam.pdf" 
    run_pipeline(target_pdf)