import json
import uuid
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "database")))
from db_manager import DBManager
from supabase import create_client, Client

from dotenv import load_dotenv
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_ROLE = os.getenv("SUPABASE_KEY")

class RubricBuilder:

    def build_rubric(self):
        print("\n--- RUBRIC BUILDER ---")
        print("Define the rubric criteria dynamically.\n")

        rubric = {
            "max_marks": 0,  # Changed key for consistency
            "criteria": []
        }

        index = 1
        while True:
            print(f"\nEnter details for Criterion {index}")

            name = input("Criterion name: ").strip()
            
            # Error handling for non-numeric input
            while True:
                try:
                    max_marks = float(input("Max marks: ").strip())
                    break
                except ValueError:
                    print("Please enter a valid number for marks.")

            required = input("Required? (y/n): ").strip().lower() == "y"
            details = input("Details / Description: ").strip()

            criterion = {
                "criterion": name,
                "max_marks": max_marks,  # ✅ FIXED: Changed from 'max_marks_of_criterion' to 'max_marks'
                "required": required,
                "details": details
            }

            rubric["criteria"].append(criterion)
            rubric["max_marks"] += max_marks

            more = input("\nAdd another criterion? (y/n): ").lower().strip()
            if more != "y":
                break

            index += 1

        print("\n✅ Rubric created successfully.\n")
        return rubric


if __name__ == "__main__":
    # Initialize DB Manager
    db = DBManager(url=SUPABASE_URL, service_key=SUPABASE_SERVICE_ROLE)

    print("\n" + "="*40)
    print("🚀 INITIAL SETUP")
    print("="*40)

    while True:
        print("\n--- QUESTION SETUP ---")
        # Ensure question_no is treated as a string to match DB schema (text)
        question_no = input("Enter question number: ").strip()
        question_text = input("Enter full question text: ").strip()
        
        try:
            max_marks = float(input("Enter total marks for this question: ").strip())
        except ValueError:
            print("❌ Invalid marks. Please enter a number.")
            continue

        # 1️⃣ SAVE QUESTION
        # We assume save_question exists in your DBManager. 
        # If your DB 'questions' table uses 'question_no' as text, this is now safe.
        try:
            question_id = db.save_question(
                question_no=question_no,
                question_text=question_text,
                max_marks=max_marks
            )
        except AttributeError:
            print("❌ Error: 'save_question' method not found in DBManager.")
            break

        if not question_id:
            print("❌ Failed to save question. Skipping...")
            continue

        # 2️⃣ SAVE MODEL ANSWER
        model_ans = input("Enter Model Answer (Press Enter to skip): ").strip()
        if model_ans:
            db.save_model_answer(question_id, question_no, model_ans)

        # 3️⃣ BUILD RUBRIC
        builder = RubricBuilder()
        rubric = builder.build_rubric()

        # 4️⃣ SAVE RUBRIC
        # This will now work because the dictionary keys match what DBManager expects
        db.save_rubric_criteria(question_id, rubric["criteria"])

        again = input("\nAdd another question? (y/n): ").strip().lower()
        if again != "y":
            break