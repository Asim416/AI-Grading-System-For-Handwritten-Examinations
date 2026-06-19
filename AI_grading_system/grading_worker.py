# grading_worker.py
import os, sys
from google import genai
from dotenv import load_dotenv
load_dotenv()


sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "database")))
from db_manager import DBManager
from grading_engine import GradingEngine

# ---------------- CONFIG ----------------

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_ROLE = os.getenv("SUPABASE_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_KEY")

client = genai.Client(api_key=GEMINI_API_KEY)
db = DBManager(SUPABASE_URL, SUPABASE_SERVICE_ROLE)

# ---------------------------------------

def build_llm_rubric(rows):
    return {
        "max_marks": sum(r["max_marks_of_criterion"] for r in rows),
        "criteria": [
            {
                "id": f"c{i+1}",
                "name": r["criterion"],
                "details": r["details"],
                "max_marks": r["max_marks_of_criterion"],
                "required": r["required"]
            }
            for i, r in enumerate(rows)
        ]
    }

def grade_single_student(student_roll, subject):
    db = DBManager(SUPABASE_URL, SUPABASE_SERVICE_ROLE)
    engine = GradingEngine(client)

    answers = db.get_student_answers_by_roll(student_roll)
    print(f"ANSWERS FOUND FOR {student_roll}:", answers)

    if not answers:
        print(f"âš  No answers found for {student_roll}")
        return

    for question_no, student_text in answers.items():

        question = db.get_question_by_no(question_no)
        if not question:
            print(f"âš  Question {question_no} missing")
            continue

        question_id = question["id"]

        rubric_rows = db.get_rubric_for_question(question_id)
        rubric = build_llm_rubric(rubric_rows)

        model_answer = db.get_model_answer(question_no)# Inside grade_single_student loop:

        result = engine.grade_answer(
            student_answer=student_text,
            question_text=question["question_text"],
            rubric=rubric,
            subject=subject,
            model_answer=model_answer
        )

        db.save_grade(
            student_roll=student_roll,
            question_no=question_no,
            marks_awarded=result.get("total_marks", 0),
            max_marks=question["max_marks"],
            feedback=result.get("feedback", ""),
            auto_graded=True
        )

        print(f"âœ… Graded {student_roll} Q{question_no}")

# ---------------- ENTRYPOINT ----------------
if __name__ == "__main__":
    student_rolls = db.get_students()
    print("STUDENTS FOUND:", student_rolls)

    if not student_rolls:
        print("âŒ No students found")
        sys.exit(0)

    for roll in student_rolls:
        print(f"\nâ–¶ Grading student: {roll}")
        grade_single_student(
            student_roll=roll,
            subject="Object Oriented programming"
        )




















