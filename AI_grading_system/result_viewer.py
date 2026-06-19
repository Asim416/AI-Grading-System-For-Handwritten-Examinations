import os
import sys

# Ensure the database folder is in the path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "database")))
from db_manager import DBManager

# --- CONFIG ---
from dotenv import load_dotenv
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_ROLE = os.getenv("SUPABASE_KEY")


def generate_student_report(roll_no):
    db = DBManager(SUPABASE_URL, SUPABASE_SERVICE_ROLE)
    records = db.get_student_score_summary(roll_no)

    if not records:
        print(f"\nâŒ No graded records found for Student: {roll_no}")
        return

    total_awarded = 0
    total_max = 0

    print("\n" + "="*45)
    print(f"ðŸ“Š GRADE SUMMARY FOR: {roll_no}")
    print("="*45)
    print(f"{'QN':<10} | {'AWARDED':<10} | {'MAX MARKS':<10}")
    print("-" * 45)

    for row in records:
        q_no = row.get('question_no', 'N/A')
        awarded = row.get('marks_awarded', 0)
        max_m = row.get('max_marks', 0)
        
        total_awarded += awarded
        total_max += max_m
        
        print(f"Q{q_no:<8} | {awarded:<10} | {max_m:<10}")

    print("-" * 45)
    percentage = (total_awarded / total_max * 100) if total_max > 0 else 0
    print(f"{'TOTAL':<10} | {total_awarded:<10} | {total_max:<10}")
    print(f"PERCENTAGE: {percentage:.2f}%")
    print("="*45 + "\n")

if __name__ == "__main__":
    student_roll = input("Enter Student Roll No to fetch marks: ").strip()
    generate_student_report(student_roll)