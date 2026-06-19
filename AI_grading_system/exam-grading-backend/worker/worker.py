import requests
from supabase import create_client
import os

# ==============================
# SUPABASE CONFIG
# ==============================
from dotenv import load_dotenv
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_ROLE = os.getenv("SUPABASE_KEY")
supabase = create_client(SUPABASE_URL, SERVICE_ROLE_KEY)


supabase.table("student_answers").insert({
            "batch_id": batch_id,
            "student_roll": student_roll,
            "question_no": ans["question_no"],
            "raw_text": ans["raw_text"],
            "cleaned_text": cleaned
        }).execute()

# ==============================
# DOWNLOAD FILE FUNCTION
# ==============================
def download_file(bucket, path, local_path):
    print("Creating signed URL...")

    signed = supabase.storage.from_(bucket).create_signed_url(
        path,
        expires_in=3600
    )

    download_url = signed["signedURL"]
    print("Downloading file...")

    response = requests.get(download_url)

    if response.status_code != 200:
        raise Exception("Download failed")

    with open(local_path, "wb") as f:
        f.write(response.content)

    print("File downloaded successfully:", local_path)


# ==============================
# TEST RUN
# ==============================
if __name__ == "__main__":
    os.makedirs("downloads", exist_ok=True)

    download_file(
        bucket="exam-files",
        path="batch-id/originals/exam.pdf",
        local_path="downloads/exam.pdf"
    )


def process_answer(batch_id, student_roll, question_no, file_path):

    # 1. OCR
    text = ocr_engine.extract_text(file_path)

    # 2. Save student answer
    db.save_student_answer(batch_id, student_roll, question_no, text)

    # 3. Fetch rubric & model answer
    rubric = db.get_rubric(batch_id)
    model_answer = db.get_model_answer(batch_id, question_no)

    # 4. Grade
    result = grading_engine.grade_answer(
        student_answer=text,
        question_text=question_text,
        rubric=rubric,
        subject=subject_domain,
        model_answer=model_answer
    )

    # 5. Store grade
    db.save_grade(
        batch_id,
        student_roll,
        question_no,
        result["total"],
        rubric["max_marks"],
        json.dumps(result)
    )
