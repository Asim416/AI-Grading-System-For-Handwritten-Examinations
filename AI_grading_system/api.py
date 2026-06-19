"""
api.py — FastAPI Backend for AI Grading System
================================================
"""

import os
import sys
import uuid
import tempfile
import traceback
from clo_extractor import CLOExtractor
from rubric_generator import RubricGenerator
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from dotenv import load_dotenv
load_dotenv()


from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks, Form, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "database")))

from db_manager import DBManager
from ocr_new import CleanPDFSegmentationPipeline
from text_cleaner import TextCleaner
from grading_engine import GradingEngine

CONFIG = {
    "SUPABASE_URL": os.getenv("SUPABASE_URL"),
    "SUPABASE_KEY": os.getenv("SUPABASE_KEY"),
    "OCR_API_KEY":  os.getenv("OCR_API_KEY"),
    "GROQ_KEY":     os.getenv("GROQ_KEY"),
}

ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
    "*",
]

app = FastAPI(
    title="AI Grading System API",
    description="Backend API for automated exam grading.",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

db = DBManager(CONFIG["SUPABASE_URL"], CONFIG["SUPABASE_KEY"])
jobs: dict = {}


# =========================================================
# PYDANTIC MODELS
# =========================================================
class RegisterUserRequest(BaseModel):
    role: str
    fullName: str
    email: str
    password: str
    identifier: Optional[str] = ""

class LoginUserRequest(BaseModel):
    email: str
    password: str

class CreatePaperRequest(BaseModel):
    course_name: str
    course_code: Optional[str] = ""
    exam_type: Optional[str] = "quiz"
    course_id: Optional[str] = None

class RubricPayload(BaseModel):
    semester: str
    course: str
    assessmentName: str
    totalMarks: int
    questions: List[Dict[str, Any]]
    courseCode: Optional[str] = ""
    course_id: Optional[str] = None 

class RubricCriterion(BaseModel):
    criterion: str
    max_marks: float
    details: str
    required: bool = True

class CreateQuestionRequest(BaseModel):
    paper_id: str
    question_no: int
    question_text: str
    max_marks: float
    model_answer: Optional[str] = ""
    rubric: list[RubricCriterion]
    is_subpart: bool = False
    part_label: Optional[str] = None
    parent_question_id: Optional[str] = None
    clo_id: Optional[str] = None

class UpdateGradeRequest(BaseModel):
    marks_awarded: float
    faculty_feedback: Optional[str] = ""

class SubmitResultsRequest(BaseModel):
    rolls: list[str]

class QuestionScorePayload(BaseModel):
    qNum: str
    earned: float
    teacherFeedback: Optional[str] = ""

class StudentPublishPayload(BaseModel):
    studentId: str
    finalScore: float
    maxScore: float
    questionBreakdown: List[QuestionScorePayload] = []

class PublishResultsRequest(BaseModel):
    results: List[StudentPublishPayload]

# ── OBE Models ────────────────────────────────────────────────────────────────
class CreateCourseRequest(BaseModel):
    course_name: str
    course_code: str

class CLOItem(BaseModel):
    clo_no:          int
    description:     str
    cognitive_level: str = "C1"

class PLOItem(BaseModel):
    plo_no:            int
    description:       str
    level_of_emphasis: int = 1

class MappingItem(BaseModel):
    clo_no: int
    plo_no: int

class SaveOBERequest(BaseModel):
    clos:             list[CLOItem]
    plos:             list[PLOItem]
    clo_plo_mapping:  list[MappingItem]

class GenerateRubricRequest(BaseModel):
    question_text:   str
    clo_id:          str
    max_marks:       float
    model_answer:    Optional[str] = ""

# =========================================================
# AUTH
# =========================================================
@app.post("/register", tags=["Auth"])
def register_user(req: RegisterUserRequest):
    try:
        auth_response = db.supabase.auth.sign_up({
            "email": req.email,
            "password": req.password,
            "options": {
                "data": {
                    "full_name": req.fullName,
                    "role": req.role.lower(),
                    "identifier": req.identifier
                }
            }
        })
        user_id = auth_response.user.id
        try:
            db.supabase.table("users").insert({
                "id": user_id,
                "email": req.email,
                "full_name": req.fullName,
                "role": req.role.lower(),
                "identifier": req.identifier
            }).execute()
        except Exception as db_error:
            raise HTTPException(status_code=400, detail=f"DB Table Error: {str(db_error)}")
        return {"message": "User registered successfully", "user_id": user_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/login", tags=["Auth"])
def login_user(req: LoginUserRequest):
    try:
        login_string = req.email.strip()
        actual_email = login_string
        if "@" not in login_string:
            user_record = db.supabase.table("users").select("email").ilike("identifier", login_string).maybe_single().execute()
            if not user_record.data:
                raise HTTPException(status_code=401, detail="Roll Number not found in system")
            actual_email = user_record.data["email"]

        auth_response = db.supabase.auth.sign_in_with_password({
            "email": actual_email,
            "password": req.password
        })
        user_metadata = auth_response.user.user_metadata or {}
        role = user_metadata.get("role", "student")
        return {
            "message": "Login successful",
            "user_id": auth_response.user.id,
            "access_token": auth_response.session.access_token,
            "role": role
        }
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Login Error: {str(e)}")


# =========================================================
# HEALTH
# =========================================================
@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}


# =========================================================
# EXAM PAPERS
# =========================================================
@app.get("/papers", tags=["Exam Setup"])
def get_all_papers():
    papers = db.get_all_exam_papers()
    return {"papers": papers}


@app.post("/papers", tags=["Exam Setup"])
def create_paper(req: CreatePaperRequest):
    paper_id = db.create_exam_paper(
        req.course_name, req.course_code,
        exam_type=req.exam_type or "quiz",
        course_id=req.course_id
    )
    if not paper_id:
        raise HTTPException(status_code=500, detail="Failed to create exam paper.")
    return {"paper_id": paper_id, "course_name": req.course_name, "course_code": req.course_code}


@app.get("/papers/{paper_id}/questions", tags=["Exam Setup"])
def get_questions_for_paper(paper_id: str):
    questions = db.get_questions_by_paper(paper_id)
    for q in questions:
        q["rubric"] = db.get_rubric(q["id"])
        q["model_answer"] = db.get_model_answer(q["question_no"])
        if not q.get("is_subpart"):
            q["subparts"] = db.get_subparts_by_parent(q["id"])
    return {"questions": questions}


# =========================================================
# OBE — COURSE, CLO, PLO ENDPOINTS
# =========================================================

@app.post("/courses", tags=["OBE"])
def create_course(req: CreateCourseRequest):
    cid = db.create_course(req.course_name, req.course_code)
    if not cid:
        raise HTTPException(status_code=500, detail="Failed to create course.")
    return {"course_id": cid, "course_name": req.course_name, "course_code": req.course_code}


@app.get("/courses", tags=["OBE"])
def get_all_courses():
    return {"courses": db.get_all_courses()}


@app.get("/courses/{course_id}/clos", tags=["OBE"])
def get_clos(course_id: str):
    return {"clos": db.get_clos_by_course(course_id)}


@app.get("/courses/{course_id}/plos", tags=["OBE"])
def get_plos(course_id: str):
    return {"plos": db.get_plos_by_course(course_id)}


@app.post("/courses/{course_id}/obe", tags=["OBE"])
def save_obe_structure(course_id: str, req: SaveOBERequest):
    """
    Saves CLOs, PLOs and their mappings for a course.
    Replaces any existing CLOs/PLOs for this course.
    """
    db.delete_clos_by_course(course_id)
    db.delete_plos_by_course(course_id)
    clo_map = db.save_clos_batch(course_id, [c.dict() for c in req.clos])
    plo_map = db.save_plos_batch(course_id, [p.dict() for p in req.plos])
    db.save_clo_plo_mappings_batch(clo_map, plo_map, [m.dict() for m in req.clo_plo_mapping])
    return {"message": f"Saved {len(req.clos)} CLOs, {len(req.plos)} PLOs."}


@app.post("/courses/{course_id}/upload-document", tags=["OBE"])
async def upload_clo_document(course_id: str, file: UploadFile = File(...)):
    """
    Upload a PDF course document. AI extracts CLOs, PLOs and mappings.
    Returns extracted data for frontend review before saving.
    """
    pdf_bytes = await file.read()
    extractor = CLOExtractor()
    result    = extractor.extract_from_pdf(pdf_bytes)
    if result.get("error"):
        raise HTTPException(status_code=422, detail=result["error"])
    return result


@app.post("/questions/generate-rubric", tags=["OBE"])
def generate_rubric(req: GenerateRubricRequest):
    """
    Auto-generates rubric criteria for a question using its CLO and cognitive level.
    Returns criteria list for teacher review before saving.
    """
    clo = db.get_clo_by_id(req.clo_id)
    if not clo:
        raise HTTPException(status_code=404, detail="CLO not found.")
    generator = RubricGenerator()
    criteria  = generator.generate(
        question_text   = req.question_text,
        clo_description = clo["description"],
        cognitive_level = clo["cognitive_level"],
        max_marks       = req.max_marks,
        model_answer    = req.model_answer or "",
    )
    return {"criteria": criteria, "clo": clo}


@app.get("/students/{roll}/clo-attainment/{paper_id}", tags=["OBE"])
def get_clo_attainment(roll: str, paper_id: str):
    """Returns CLO and PLO attainment percentages for one student on one paper."""
    return db.get_clo_attainment(roll, paper_id)
# =========================================================
# QUESTIONS & RUBRICS
# =========================================================
@app.post("/questions", tags=["Exam Setup"])
def create_question(req: CreateQuestionRequest):
    q_id = db.save_question(
        question_no=req.question_no,
        question_text=req.question_text,
        max_marks=req.max_marks,
        paper_id=req.paper_id,
        parent_question_id=req.parent_question_id,
        part_label=req.part_label,
        is_subpart=req.is_subpart,
        clo_id=req.clo_id
    )
    if not q_id:
        raise HTTPException(status_code=500, detail="Failed to save question.")
    if req.model_answer:
        db.save_model_answer(q_id, req.question_no, req.model_answer)
    if req.rubric:
        criteria = [c.model_dump() for c in req.rubric]
        db.save_rubric_criteria(q_id, criteria)
    return {"question_id": q_id, "question_no": req.question_no, "message": f"Question {req.question_no} saved successfully."}

@app.get("/api/rubrics", tags=["Faculty"])
def get_faculty_rubrics(authorization: str = Header(None)):
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token.")
        token = authorization.split(" ")[1]
        user_response = db.supabase.auth.get_user(token)
        faculty_id = user_response.user.id

        result = db.supabase.table("rubrics").select("*").eq("faculty_id", faculty_id).execute()
        rows = result.data
        print(f"🟢 Fetched {len(rows)} rubric rows for faculty {faculty_id}")

        # --- STEP 1: Build question_id → paper_id from questions table ---
        #all_question_ids = list(set(
            #row.get("question_id") for row in rows if row.get("question_id")
        #))
        #question_to_paper = {}
        #if all_question_ids:
            #q_res = db.supabase.table("questions").select("id, paper_id").in_("id", all_question_ids).execute()
            #for q in q_res.data:
                #if q.get("id") and q.get("paper_id"):
                    #question_to_paper[q["id"]] = q["paper_id"]
        # Pre-build question_id → paper_id AND question metadata map in ONE bulk query
        all_question_ids = list(set(
            row.get("question_id") for row in rows if row.get("question_id")
        ))
        question_to_paper = {}
        question_meta = {}  # question_id → {paper_id, is_subpart, part_label}
        if all_question_ids:
            #q_res = db.supabase.table("questions").select("id, paper_id, is_subpart, part_label").in_("id", all_question_ids).execute()
            #for q in q_res.data:
                #if q.get("id") and q.get("paper_id"):
                    #question_to_paper[q["id"]] = q["paper_id"]
                    #question_meta[q["id"]] = {
                        #"is_subpart": q.get("is_subpart", False),
                        #"part_label": q.get("part_label", "") or ""
                    #}
            q_res = db.supabase.table("questions").select("id, paper_id, is_subpart, part_label, parent_question_id,clo_id").in_("id", all_question_ids).execute()
            for q in q_res.data:
                if q.get("id") and q.get("paper_id"):
                    question_to_paper[q["id"]] = q["paper_id"]
                    question_meta[q["id"]] = {
                        "is_subpart": q.get("is_subpart", False),
                        "part_label": q.get("part_label", "") or "",
                        "parent_question_id": q.get("parent_question_id", "") or "",  
                        "clo_id": q.get("clo_id", "") or ""
        }

        # --- STEP 2: For rubric rows with no question_id, find paper_id by
        # looking up question_no + assessment_name directly in the questions table ---
        assessment_to_paper = {}
        rows_missing_q_id = [r for r in rows if not r.get("question_id")]
        if rows_missing_q_id:
            # Get unique (question_no, assessment_name, course, semester) combos
            unique_qnos = list(set(r.get("question_no") for r in rows_missing_q_id if r.get("question_no")))
            if unique_qnos:
                # Find questions with matching question_no
                qno_res = db.supabase.table("questions").select("id, question_no, paper_id").in_("question_no", unique_qnos).execute()
                # For each rubric row missing question_id, try to match via question_no
                for r in rows_missing_q_id:
                    qno = r.get("question_no")
                    semester = r.get("semester", "")
                    course = r.get("course", "")
                    assessment_name = r.get("assessment_name", "")
                    a_key = f"{semester}_{course}_{assessment_name}"
                    if a_key in assessment_to_paper:
                        continue
                    # Find matching question rows with same question_no
                    matching_qs = [q for q in qno_res.data if str(q.get("question_no")) == str(qno) and q.get("paper_id")]
                    if matching_qs:
                        # Verify by checking if exam_papers record matches course+semester
                        for mq in matching_qs:
                            ep_check = db.supabase.table("exam_papers").select("id, course_name, course_code")\
                                .eq("id", mq["paper_id"])\
                                .maybe_single().execute()
                            if ep_check.data:
                                ep_course = ep_check.data.get("course_name", "")
                                ep_semester = ep_check.data.get("semester", "")
                                if ep_course == course and ep_semester == semester:
                                    assessment_to_paper[a_key] = mq["paper_id"]
                                    print(f"✅ Fallback matched: {a_key} → {mq['paper_id']}")
                                    break
        print(f"🔍 fallback assessment_to_paper map size: {len(assessment_to_paper)}")

        # --- STEP 3: Build assessments_map ---
        assessments_map = {}
        for row in rows:
            semester = row.get("semester", "Unknown Semester")
            course = row.get("course", "Unknown Course")
            assessment_name = row.get("assessment_name", "Unknown Assessment")
            assessment_key = f"{semester}_{course}_{assessment_name}"

            if assessment_key not in assessments_map:
                real_paper_id = None

                # Try 1: via question_id → paper_id map
                q_id_for_lookup = row.get("question_id")
                if q_id_for_lookup:
                    real_paper_id = question_to_paper.get(q_id_for_lookup)

                # Try 2: via exam_papers course_name + course_code(semester) map
                if not real_paper_id:
                    ep_key = f"{semester}__{course}"
                    real_paper_id = assessment_to_paper.get(ep_key)

         
                if not real_paper_id:
                    # This assessment has no exam_papers record (old data).
                    # Create one now so future edits work correctly.
                    new_paper_id = str(uuid.uuid4())
                    try:
                        db.supabase.table("exam_papers").insert({
                            "id": new_paper_id,
                            "course_name": course,
                            "semester": semester
                        }).execute()
                        # Also update all rubric rows for this assessment
                        # so question_id lookup works next time
                        assessment_to_paper[f"{semester}__{course}"] = new_paper_id
                        real_paper_id = new_paper_id
                        print(f"✅ Created missing exam_papers record for: {assessment_key} → {new_paper_id}")
                    except Exception as ep_err:
                        print(f"⚠️ Could not create exam_papers record: {ep_err}")
                        continue
                assessments_map[assessment_key] = {
                    "id": real_paper_id,
                    "semester": semester,
                    "course": course,
                    "assessmentName": assessment_name,
                    "totalMarks": row.get("total_marks", 0),
                    "questions_map": {}
                }

            # Skip rows whose assessment couldn't be mapped
            if assessment_key not in assessments_map:
                continue

            #q_id = row.get("question_id", "unknown_q_id")
            #if q_id not in assessments_map[assessment_key]["questions_map"]:
                #assessments_map[assessment_key]["questions_map"][q_id] = {
                    #"id": q_id,
                    #"qNum": row.get("question_no", "?"),
                    #"text": row.get("question", ""),
                    #"totalMarks": 0,
                    #"isSubpart": row.get("is_subpart", False),
                    #"partLabel": row.get("part_label", ""),
                    #"criteria": []
                #}
            q_id = row.get("question_id", "unknown_q_id")
            if q_id not in assessments_map[assessment_key]["questions_map"]:
                meta = question_meta.get(q_id, {})
                assessments_map[assessment_key]["questions_map"][q_id] = {
                    "id": q_id,
                    "qNum": row.get("question_no", "?"),
                    "text": row.get("question", ""),
                    "totalMarks": 0,
                    "isSubpart": meta.get("is_subpart", False),
                    "partLabel": meta.get("part_label", "") or "",
                    "parentId": meta.get("parent_question_id", "") or "",
                    "cloId": meta.get("clo_id", "") or "", 
                    "criteria": []
                }

            criterion_marks = row.get("max_marks_of_criterion", 0) or 0
            assessments_map[assessment_key]["questions_map"][q_id]["criteria"].append({
                "id": row.get("id", ""),
                "rubricName": row.get("criterion", ""),
                "description": row.get("details", ""),
                "marks": criterion_marks,
                "isRequired": row.get("required", True)
            })

            assessments_map[assessment_key]["questions_map"][q_id]["totalMarks"] += criterion_marks

        final_assessments = []
        for a_key, a_data in assessments_map.items():
            a_data["questions"] = list(a_data["questions_map"].values())
            del a_data["questions_map"]
            final_assessments.append(a_data)

        print(f"✅ Returning {len(final_assessments)} assessments")
        return {"assessments": final_assessments}

    except Exception as e:
        print(f"❌ Fetch Rubrics Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
@app.post("/api/rubrics", tags=["Faculty"])
def save_rubric_from_dashboard(payload: RubricPayload, authorization: str = Header(None)):
    """
    Saves the assessment to BOTH the questions table AND the rubrics table.
    BUG FIX: The rubric bulk insert was placed after a raise statement (dead code).
    It is now correctly placed and executes every time.
    """
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="You are not logged in. Missing token.")
        token = authorization.split(" ")[1]
        if token in ["null", "undefined", ""]:
            raise HTTPException(status_code=401, detail="Your session expired. Please log out and log in again.")

        user_response = db.supabase.auth.get_user(token)
        faculty_id = user_response.user.id

        user_record = db.supabase.table("users").select("full_name").eq("id", faculty_id).execute()
        faculty_name = user_record.data[0]["full_name"] if user_record.data else "Unknown Faculty"

        # Generate one paper ID for this whole assessment
        assessment_group_id = str(uuid.uuid4())

        # STEP 0: Save to exam_papers table
        try:
            paper_data = {
                "id": assessment_group_id,
                "course_name": payload.course,
                "course_code": payload.courseCode,
                "semester":payload.semester,
                "exam_type":payload.assessmentName
            }
            if payload.course_id:
                paper_data["course_id"] = payload.course_id
            db.supabase.table("exam_papers").insert(paper_data).execute()
        except Exception as paper_err:
            raise HTTPException(status_code=400, detail=f"Error saving to exam_papers table: {str(paper_err)}")

        # Build a map of React temp IDs → real DB UUIDs
        id_map = {}
        for q in payload.questions:
            id_map[q.get("id")] = str(uuid.uuid4())

        db_rows = []  # ← Collect all rubric rows here

        # Loop through every question
        for q in payload.questions:
            front_id = q.get("id")
            db_question_id = id_map.get(front_id, str(uuid.uuid4()))
            q_max_marks = float(q.get("totalMarks", 0))
            is_sub = q.get("isSubpart", False)
            front_parent_id = q.get("parentId")
            real_parent_id = id_map.get(front_parent_id) if is_sub and front_parent_id else None

            # STEP 1: Save to questions table
            question_data = {
                "id": db_question_id,
                "question_no": str(q["qNum"]),
                "question_text": q["text"],
                "max_marks": q_max_marks,
                "paper_id": assessment_group_id,
                "is_subpart": is_sub,
                "part_label": q.get("partLabel", None) if is_sub else None,
                "parent_question_id": real_parent_id,
                "clo_id": q.get("cloId") or None
            }
            try:
                db.supabase.table("questions").insert(question_data).execute()
            except Exception as q_err:
                raise HTTPException(status_code=400, detail=f"Error saving to questions table: {str(q_err)}")

            # STEP 2: Build rubric rows for this question
            # BUG FIX: Previously these rows were collected but NEVER inserted due to
            # the insert call being placed after a raise statement (dead code).
            # Now we collect all rows and insert them correctly after the loop.
            for c in q.get("criteria", []):
                row = {
                    "id": str(uuid.uuid4()),
                    "faculty_id": faculty_id,
                    "faculty_name": faculty_name,
                    "semester": payload.semester,
                    "course": payload.course,
                    "assessment_name": payload.assessmentName,
                    "total_marks": payload.totalMarks,
                    "question_id": db_question_id,
                    "question_no": str(q["qNum"]),
                    "question": q["text"],
                    "criterion": c.get("rubricName", ""),
                    "details": c.get("description", ""),
                    "max_marks_of_criterion": c.get("marks", 0),
                    "required": c.get("isRequired", True)
                }
                db_rows.append(row)

        # STEP 3: Bulk insert all rubric rows into the rubrics table
        # BUG FIX: This block was previously guarded by `if not db_rows: raise ...`
        # which meant the insert line after the raise was NEVER executed.
        # Now: if no criteria exist we raise; otherwise we insert correctly.
        if not db_rows:
            raise HTTPException(
                status_code=400,
                detail="No rubric criteria found. Please add at least one criterion per question before saving."
            )

        # ← This line now actually runs (it never did before)
        db.supabase.table("rubrics").insert(db_rows).execute()
        print(f"✅ Inserted {len(db_rows)} rubric rows for assessment '{payload.assessmentName}'")

        return {
            "message": "Rubric saved successfully",
            "rubric": {
                "id": assessment_group_id,
                "semester": payload.semester,
                "course": payload.course,
                "assessmentName": payload.assessmentName,
                "totalMarks": payload.totalMarks,
                "questions": payload.questions
            }
        }

    except Exception as e:
        print(f"❌ Save Rubric Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))



@app.put("/api/rubrics/{assessment_id}", tags=["Faculty"])
def update_rubric(assessment_id: str, payload: RubricPayload, authorization: str = Header(None)):
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token.")
        token = authorization.split(" ")[1]
        user_response = db.supabase.auth.get_user(token)
        faculty_id = user_response.user.id

        user_record = db.supabase.table("users").select("full_name").eq("id", faculty_id).execute()
        faculty_name = user_record.data[0]["full_name"] if user_record.data else "Unknown Faculty"

        # Step 1: Get all CURRENT question IDs for this paper
        q_ids_res = db.supabase.table("questions").select("id").eq("paper_id", assessment_id).execute()
        existing_q_ids = set(q["id"] for q in q_ids_res.data)

        # Step 2: Map IDs (Preserve existing UUIDs to protect grades/answers, generate new ones for newly added questions)
        id_map = {}
        for q in payload.questions:
            front_id = str(q.get("id"))
            if front_id in existing_q_ids:
                id_map[front_id] = front_id  # Keep original! Protects grades & answers.
            else:
                id_map[front_id] = str(uuid.uuid4()) # Generate new for new questions

        # Step 3: Find questions that were DELETED from the UI
        kept_db_ids = set(id_map[str(q.get("id"))] for q in payload.questions if str(q.get("id")) in existing_q_ids)
        questions_to_delete = [qid for qid in existing_q_ids if qid not in kept_db_ids]

        # Step 4: Safely delete ONLY the questions the user explicitly removed
        if questions_to_delete:
            for qid in questions_to_delete:
                db.supabase.table("grades").delete().eq("question_id", qid).execute()
                db.supabase.table("student_answers").delete().eq("question_id", qid).execute()
                db.supabase.table("model_answers").delete().eq("question_id", qid).execute()
                db.supabase.table("rubrics").delete().eq("question_id", qid).execute()
                db.supabase.table("questions").delete().eq("id", qid).execute()
            print(f"🗑️ Deleted {len(questions_to_delete)} explicitly removed questions.")

        # Step 5: Wipe old rubric criteria so we can cleanly insert the updated ones. 
        if existing_q_ids:
            for qid in existing_q_ids:
                db.supabase.table("rubrics").delete().eq("question_id", qid).execute()

        # Step 6: Upsert (Update existing / Insert new) Questions
        questions_to_upsert = []
        db_rows = []

        for q in payload.questions:
            front_id = str(q.get("id"))
            db_question_id = id_map[front_id]
            q_max_marks = float(q.get("totalMarks", 0))
            is_sub = q.get("isSubpart", False)
            front_parent_id = q.get("parentId")
            real_parent_id = id_map.get(front_parent_id) if is_sub and front_parent_id else None

            questions_to_upsert.append({
                "id": db_question_id,
                "question_no": str(q["qNum"]),
                "question_text": q["text"],
                "max_marks": q_max_marks,
                "paper_id": assessment_id,
                "is_subpart": is_sub,
                "part_label": q.get("partLabel", None) if is_sub else None,
                "parent_question_id": real_parent_id,
                "clo_id": q.get("cloId") or None
            })

            for c in q.get("criteria", []):
                db_rows.append({
                    "id": str(uuid.uuid4()),
                    "faculty_id": faculty_id,
                    "faculty_name": faculty_name,
                    "semester": payload.semester,
                    "course": payload.course,
                    "assessment_name": payload.assessmentName,
                    "total_marks": payload.totalMarks,
                    "question_id": db_question_id,
                    "question_no": str(q["qNum"]),
                    "question": q["text"],
                    "criterion": c.get("rubricName", ""),
                    "details": c.get("description", ""),
                    "max_marks_of_criterion": c.get("marks", 0),
                    "required": c.get("isRequired", True)
                })

        # Execute Upsert for questions
        if questions_to_upsert:
            db.supabase.table("questions").upsert(questions_to_upsert).execute()
        
        # Execute Insert for rubrics
        if db_rows:
            db.supabase.table("rubrics").insert(db_rows).execute()

        print(f"✅ Updated rubric '{payload.assessmentName}' without losing grades/answers!")
        return {
            "message": "Rubric updated successfully",
            "rubric": {
                "id": assessment_id,
                "semester": payload.semester,
                "course": payload.course,
                "assessmentName": payload.assessmentName,
                "totalMarks": payload.totalMarks,
                "questions": payload.questions
            }
        }

    except Exception as e:
        print(f"❌ Update Rubric Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/rubrics/{assessment_id}", tags=["Faculty"])
@app.delete("/api/rubrics/{assessment_id}", tags=["Faculty"])
def delete_rubric(assessment_id: str, authorization: str = Header(None)):
    """Delete a rubric and its questions from the DB."""
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token.")
        token = authorization.split(" ")[1]
        db.supabase.auth.get_user(token)  # validate token

        # Step 1: Get all question IDs for this paper
        q_ids_res = db.supabase.table("questions").select("id").eq("paper_id", assessment_id).execute()
        q_ids = [q["id"] for q in q_ids_res.data]

        if q_ids:
            # Step 2: Delete child records explicitly per question ID
            for qid in q_ids:
                db.supabase.table("grades").delete().eq("question_id", qid).execute()
                db.supabase.table("student_answers").delete().eq("question_id", qid).execute()
                db.supabase.table("model_answers").delete().eq("question_id", qid).execute()
                db.supabase.table("rubrics").delete().eq("question_id", qid).execute()
            
            print(f"✅ Cleared all child dependencies for {len(q_ids)} questions")

            # Step 3: Delete subparts first, then parent questions
            db.supabase.table("questions").delete().eq("paper_id", assessment_id).eq("is_subpart", True).execute()
            db.supabase.table("questions").delete().eq("paper_id", assessment_id).execute()
            print(f"✅ Deleted questions for paper {assessment_id}")

        # Step 4: Delete the exam paper record
        db.supabase.table("exam_papers").delete().eq("id", assessment_id).execute()
        print(f"✅ Deleted exam_paper {assessment_id}")

        print(f"✅ Fully deleted rubric with paper_id: {assessment_id}")
        return {"message": "Rubric deleted successfully", "id": assessment_id}

    except Exception as e:
        print(f"❌ Delete Rubric Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
# =========================================================
# BATCH GRADING PIPELINE
# =========================================================
def _run_grading_pipeline(job_id: str, assessment_name: str, course: str, semester: str, files_data: list[dict]):
    job = jobs[job_id]
    results = []
    total = len(files_data)
    db = DBManager(CONFIG["SUPABASE_URL"], CONFIG["SUPABASE_KEY"])

    try:
        rubric_res = db.supabase.table("rubrics").select("question_id")\
            .eq("assessment_name", assessment_name)\
            .eq("course", course)\
            .eq("semester", semester)\
            .limit(1).execute()
        if not rubric_res.data:
            raise Exception(f"Could not find rubric data for {course} - {assessment_name}")
        first_q_id = rubric_res.data[0]["question_id"]
        q_res = db.supabase.table("questions").select("paper_id").eq("id", first_q_id).maybe_single().execute()
        if not q_res.data or not q_res.data.get("paper_id"):
            raise Exception("Could not find the linked Exam Paper ID in the questions table.")
        paper_id = q_res.data["paper_id"]
    except Exception as e:
        job["status"] = "failed"
        job["error"] = f"Failed to link rubric to exam paper: {str(e)}"
        return

    for i, file_info in enumerate(files_data):
        filename = file_info["filename"]
        pdf_bytes = file_info["bytes"]
        job["current_file"] = filename

        try:
            job["progress"] = int((i / total) * 100) + 5
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                tmp.write(pdf_bytes)
                tmp_path = tmp.name

            ocr = CleanPDFSegmentationPipeline(CONFIG["OCR_API_KEY"])
            ocr_result = ocr.process_pdf(tmp_path)
            os.remove(tmp_path)

            roll = (ocr_result["student_info"].get("roll_number") or "").strip()
            student_name = (ocr_result["student_info"].get("name") or roll).strip()

            if not roll:
                results.append({
                    "id": str(uuid.uuid4()),
                    "studentId": "Unknown",
                    "name": filename,
                    "course": course,
                    "semester": semester,
                    "courseCode": "N/A",
                    "error": "Could not extract roll number from PDF.",
                    "aiScore": 0,
                    "maxScore": 0,
                    "finalScore": 0,
                    "questionBreakdown": []
                })
                continue

            job["progress"] = int((i / total) * 100) + 15
            db.upload_answer_sheet(roll=roll, pdf_bytes=pdf_bytes)

            job["progress"] = int((i / total) * 100) + 30
            cleaner = TextCleaner(subject_domain="General")
            q_map = db.get_question_id_map()

            try:
                db.supabase.table("student_answers").delete().eq("student_roll", roll).execute()
            except:
                pass

            grouped_answers = {}
            current_parent_qno = None

            for ans in ocr_result.get("answers", []):
                raw_qno = str(ans.get("question_no", "")).strip()
                part_label = str(ans.get("part_label", "")).strip()
                extracted_digits = ''.join(filter(str.isdigit, raw_qno))
                if extracted_digits:
                    current_parent_qno = extracted_digits
                    pure_qno = extracted_digits
                else:
                    pure_qno = current_parent_qno
                    if raw_qno.isalpha() and not part_label:
                        part_label = raw_qno
                if not pure_qno:
                    continue
                text = ans.get("raw_text", "").strip()
                if not text:

                     continue 
                prefix = f"Part {part_label.upper()}: " if part_label else ""
                formatted_text = f"{prefix}{text}\n"
                if pure_qno in grouped_answers:
                    grouped_answers[pure_qno]["raw_text"] += "\n" + formatted_text
                else:
                    grouped_answers[pure_qno] = {"raw_text": formatted_text, "q_id": q_map.get(pure_qno)}

            for pure_qno, data in grouped_answers.items():
                raw = data["raw_text"]
                cleaned = cleaner.clean_text(raw, f"Q{pure_qno}")
                data["cleaned_text"] = cleaned
                db.save_student_answer(
                    roll=roll, qno=pure_qno, raw_text=raw, cleaned_text=cleaned,
                    question_id=data["q_id"], student_name=student_name
                )

            job["progress"] = int((i / total) * 100) + 50
            grader = GradingEngine(CONFIG["GROQ_KEY"])
            questions = db.get_gradeable_questions_by_paper(paper_id)
            questions.sort(key=lambda x: (
                int(x["question_no"]) if str(x["question_no"]).isdigit() else str(x["question_no"]),
                x.get("part_label") or ""
            ))
            # ✅ FIX 1: Safely delete OLD grades for this specific paper before re-grading
            q_ids = [q["id"] for q in questions if "id" in q]
            if q_ids:
                try:
                    # Delete by question_id (primary link)
                    db.supabase.table("grades")\
                        .delete()\
                        .in_("question_id", q_ids)\
                        .ilike("student_roll", roll)\
                        .execute()
                    # Also delete any orphaned grades by roll+question_no for this paper's questions
                    q_nos = list(set(str(q["question_no"]) for q in questions))
                    if q_nos:
                        db.supabase.table("grades")\
                            .delete()\
                            .ilike("student_roll", roll)\
                            .in_("question_no", q_nos)\
                            .execute()
                    print(f"✅ Cleared old grades for {roll} before re-grading")
                except Exception as e:
                    print(f"Warning clearing old grades: {e}")

            from collections import defaultdict
            parent_groups = defaultdict(list)
            for q in questions:
                parent_id = q.get("parent_question_id") or q["id"]
                parent_groups[parent_id].append(q)
            # ✅ FIX 2: Calculate totals dynamically during the loop (Prevents pulling in other courses)
            total_awarded = 0.0
            total_max = 0.0
            formatted_breakdown = []
            for q in questions:
                pure_qno = ''.join(filter(str.isdigit, str(q["question_no"])))
                q_id = q["id"]
                part_label = str(q.get("part_label") or "").lower()
                answer_key = f"{pure_qno}{part_label}" if part_label else pure_qno

                mem_data = grouped_answers.get(pure_qno)
                student_text = mem_data["cleaned_text"] if mem_data else ""
                if not student_text and mem_data:
                    student_text = mem_data["raw_text"]

                sibling_context = None
                if part_label and q.get("parent_question_id"):
                    siblings = parent_groups.get(q["parent_question_id"], [])
                    context_parts = []
                    for sib in siblings:
                        sib_label = sib.get("part_label", "")
                        sib_key = f"{sib['question_no']}{sib_label}" if sib_label else str(sib["question_no"])
                        sib_pure = ''.join(filter(str.isdigit, sib_key))
                        sib_mem = grouped_answers.get(sib_pure)
                        sib_answer = sib_mem["cleaned_text"] if sib_mem else ""
                        if sib_answer and sib_label != part_label:
                            context_parts.append(f"Part {sib_label}: {sib_answer[:300]}")
                    if context_parts:
                        sibling_context = "\n".join(context_parts)

                if student_text and str(student_text).strip() != "":
                    try:
                        rubric = db.get_rubric(q_id)
                        # Fetch CLO context if available
                        clo_desc_g, cog_level_g = None, None
                        if q.get("clo_id"):
                            clo_g = db.get_clo_by_id(q["clo_id"])
                            if clo_g:
                                clo_desc_g  = clo_g.get("description")
                                cog_level_g = clo_g.get("cognitive_level")
                        res = grader.grade_answer(
                            question_text=q["question_text"],
                            model_answer=q.get("model_answer", ""),
                            student_answer=student_text,
                            rubric=rubric,
                            max_marks=q["max_marks"],
                            clo_description=clo_desc_g,
                            cognitive_level=cog_level_g
                        )
                        db.save_grade(
                            student_roll=roll, question_no=answer_key,
                            marks_awarded=res["total_marks"], max_marks=q["max_marks"],
                            feedback=res["feedback"], auto_graded=True,
                            question_id=q_id, faculty_feedback=None
                        )
                        # Add dynamically
                        total_awarded += float(res["total_marks"])
                        total_max += float(q["max_marks"])
                        formatted_breakdown.append({
                            "qNum": str(q["question_no"]),
                            "topic": f"Question {q['question_no']}",
                            "earned": res["total_marks"],
                            "max": q["max_marks"],
                            "feedback": res["feedback"],
                            "teacherFeedback": ""
                        })
                    except Exception as e:
                        db.save_grade(
                            student_roll=roll, question_no=answer_key,
                            marks_awarded=0.0, max_marks=q["max_marks"],
                            feedback=f"Grading error: {str(e)}", auto_graded=False,
                            question_id=q_id, faculty_feedback=None
                        )
                        total_max += float(q["max_marks"])
                        formatted_breakdown.append({
                            "qNum": str(q["question_no"]), "topic": f"Question {q['question_no']}",
                            "earned": 0.0, "max": q["max_marks"], "feedback": f"Grading error: {str(e)}", "teacherFeedback": ""
                        })
                else:
                    db.save_grade(
                        student_roll=roll, question_no=answer_key,
                        marks_awarded=0.0, max_marks=q["max_marks"],
                        feedback="Not attempted / answer not found in scan.",
                        auto_graded=True, question_id=q_id, faculty_feedback=None
                    )

          # ✅ FIX: Only fetch grades for THIS paper's questions, not all grades for the roll
            if q_ids:
                graded_res = db.supabase.table("grades")\
                    .select("*")\
                    .ilike("student_roll", roll)\
                    .in_("question_id", q_ids)\
                    .execute()
                graded_questions = graded_res.data or []
            else:
                graded_questions = []

            total_awarded = sum(gq.get("marks_awarded", 0) for gq in graded_questions)
            total_max = sum(gq.get("max_marks", 0) for gq in graded_questions)

            formatted_breakdown = []
            for gq in graded_questions:
                formatted_breakdown.append({
                    "qNum": str(gq.get("question_no", "")),
                    "topic": f"Question {gq.get('question_no')}",
                    "earned": gq.get("marks_awarded", 0),
                    "max": gq.get("max_marks", 0),
                    "feedback": gq.get("feedback", ""),
                    "teacherFeedback": gq.get("faculty_feedback", "")
                })

            results.append({
                "id": str(uuid.uuid4()),
                "studentId": roll or "Unknown",
                "name": student_name or "Unknown",
                "course": course,
                "semester": semester,
                "courseCode": "N/A",
                "aiScore": total_awarded,
                "maxScore": total_max,
                "finalScore": total_awarded,
                "detailedAiFeedback": "AI Grading complete. Please review the detailed breakdown.",
                "teacherFeedback": "",
                "questionBreakdown": formatted_breakdown,
                "answer_sheet_url": db.get_answer_sheet_url(roll)
            })

        except Exception as e:
            results.append({
                "id": str(uuid.uuid4()),
                "studentId": roll if 'roll' in locals() else "Unknown",
                "name": filename,
                "course": course,
                "semester": semester,
                "courseCode": "N/A",
                "aiScore": 0,
                "maxScore": 0,
                "finalScore": 0,
                "questionBreakdown": [],
                "error": str(e)
            })
            print(f"[Pipeline Error] {filename}: {traceback.format_exc()}")

    job["results"] = results
    job["status"] = "done"
    job["progress"] = 100
    job["current_file"] = None


@app.post("/grade/batch", tags=["Grading"])
async def start_batch_grading(
    background_tasks: BackgroundTasks,
    assessment_name: str = Form(...),
    course: str = Form(...),
    semester: str = Form(...),
    files: list[UploadFile] = File(...)
):
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded.")
    files_data = []
    for f in files:
        content = await f.read()
        files_data.append({"filename": f.filename, "bytes": content})

    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "status": "running", "progress": 0, "current_file": None,
        "total_files": len(files_data), "results": [], "error": None,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    background_tasks.add_task(_run_grading_pipeline, job_id, assessment_name, course, semester, files_data)
    return {"job_id": job_id, "message": f"Grading started for {len(files_data)} file(s)."}


@app.get("/grade/status/{job_id}", tags=["Grading"])
def get_grading_status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    return jobs[job_id]


# =========================================================
# STUDENT RESULTS
# =========================================================
@app.get("/students", tags=["Results"])
def get_all_graded_students(authorization: str = Header(None)):
    """
    BUG FIX: Previously only the last graded student showed up because:
    1. get_students() might return only recently active rolls
    2. The grouping loop overwrote a student's data if they appeared twice

    FIX: Query the grades table directly using this faculty's question IDs,
    then group by student roll — so ALL students are always returned.
    """
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token.")
        token = authorization.split(" ")[1]

        try:
            user_response = db.supabase.auth.get_user(token)
            faculty_id = user_response.user.id
        except Exception:
            raise HTTPException(status_code=401, detail="Session expired.")

        # 1. Get all question IDs + metadata belonging to this faculty's rubrics
        r_res = db.supabase.table("rubrics").select("question_id, course, semester, assessment_name").eq("faculty_id", faculty_id).execute()
        if not r_res.data:
            return {"students": []}

        # Build lookup: question_id → {course, semester, assessment_name}
        q_info_map = {
            r["question_id"]: {
                "course": r.get("course", "Unknown"),
                "semester": r.get("semester", "Unknown"),
                "assessment_name": r.get("assessment_name", "Unknown")
            }
            for r in r_res.data
        }
        faculty_q_ids = list(q_info_map.keys())

        # 2. FIX: Fetch grades by question_id (new data) AND by question_no (old data)
        # This ensures ALL students show regardless of when they were graded.
        grades_res = db.supabase.table("grades").select("*").in_("question_id", faculty_q_ids).execute()
        all_grades = grades_res.data
        seen_ids = set(g["id"] for g in all_grades)

        # Also catch old grades that may not have question_id linked correctly
        faculty_question_nos = list(set(r.get("question_no", "") for r in r_res.data if r.get("question_no")))
        if faculty_question_nos:
            extra_res = db.supabase.table("grades").select("*").in_("question_no", faculty_question_nos).execute()
            for g in extra_res.data:
                if g["id"] not in seen_ids:
                    all_grades.append(g)
                    seen_ids.add(g["id"])

        if not all_grades:
            return {"students": []}

        # 3. Group grades by (student_roll + assessment) so each assessment shows separately
        # Key: roll + assessment_name so one student with 2 assessments shows as 2 rows
        grouped: Dict[str, dict] = {}

        for g in all_grades:
            roll = g.get("student_roll", "Unknown")
            q_id = g.get("question_id")
            info = q_info_map.get(q_id, {})
            course = info.get("course", "Unknown")
            semester = info.get("semester", "Unknown")
            assessment_name = info.get("assessment_name", "Unknown")

            # Use roll + assessment as unique key so multiple assessments per student both show
            group_key = f"{roll}__{assessment_name}"

            if group_key not in grouped:
                grouped[group_key] = {
                    "roll": roll,
                    "course": course,
                    "semester": semester,
                    "assessment_name": assessment_name,
                    "grades": []
                }
            grouped[group_key]["grades"].append(g)

        # 4. Build the final student list
        students = []
        for group_key, group in grouped.items():
            roll = group["roll"]
            my_grades = group["grades"]

            total_awarded = sum(g.get("marks_awarded", 0) for g in my_grades)
            total_max = sum(g.get("max_marks", 0) for g in my_grades)

            formatted_breakdown = []
            for gq in my_grades:
                formatted_breakdown.append({
                    "qNum": str(gq.get("question_no", "")),
                    "topic": f"Question {gq.get('question_no')}",
                    "earned": gq.get("marks_awarded", 0),
                    "max": gq.get("max_marks", 0),
                    "feedback": gq.get("feedback", ""),
                    "teacherFeedback": gq.get("faculty_feedback", "")
                })

            # Get student name from student_answers table (case-insensitive)
            name_res = db.supabase.table("student_answers").select("student_name").ilike("student_roll", roll).limit(1).execute()
            student_name = name_res.data[0].get("student_name") or roll if name_res.data else roll
            #student_name = name_res.data[0].get("student_name", roll) if name_res.data else roll

            students.append({
                "roll": roll,
                "name": student_name,
                "course": group["course"],
                "semester": group["semester"],
                "assessment_name": group["assessment_name"],
                "total_awarded": total_awarded,
                "total_max": total_max,
                "percentage": round((total_awarded / total_max * 100), 2) if total_max else 0,
                "detailedAiFeedback": "AI Grading complete. Please review the detailed breakdown.",
                "questionBreakdown": formatted_breakdown,
                "answer_sheet_url": db.get_answer_sheet_url(roll)
            })

        print(f"✅ Returning {len(students)} student-assessment records for faculty {faculty_id}")
        return {"students": students}

    except Exception as e:
        print(f"Error fetching students: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/students/{roll}/results", tags=["Results"])
def get_student_results(roll: str):
    grades = db.get_full_grade_details(roll)
    if not grades:
        raise HTTPException(status_code=404, detail=f"No grades found for {roll}.")
    total_awarded = sum(g.get("marks_awarded", 0) for g in grades)
    total_max = sum(g.get("max_marks", 0) for g in grades)
    return {
        "roll": roll,
        "name": db.get_student_name_from_answers(roll),
        "total_awarded": total_awarded,
        "total_max": total_max,
        "percentage": round((total_awarded / total_max * 100), 2) if total_max else 0,
        "answer_sheet_url": db.get_answer_sheet_url(roll),
        "grades": grades
    }


@app.get("/students/{roll}/answer-sheet-url", tags=["Results"])
def get_answer_sheet_url(roll: str):
    url = db.get_answer_sheet_url(roll)
    if not url:
        raise HTTPException(status_code=404, detail=f"No answer sheet found for {roll}.")
    return {"roll": roll, "url": url}


# =========================================================
# FACULTY GRADE EDITING
# =========================================================
@app.put("/grades/{grade_id}", tags=["Faculty Review"])
def update_grade(grade_id: str, req: UpdateGradeRequest):
    ok = db.update_grade(
        grade_id=grade_id,
        marks_awarded=req.marks_awarded,
        faculty_feedback=req.faculty_feedback or ""
    )
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to update grade.")
    return {"grade_id": grade_id, "message": "Grade updated successfully."}


# =========================================================
# SUBMIT / PUBLISH RESULTS
# =========================================================
@app.post("/results/submit", tags=["Faculty Review"])
def submit_results(req: SubmitResultsRequest):
    if not req.rolls:
        raise HTTPException(status_code=400, detail="No roll numbers provided.")
    summary = []
    for roll in req.rolls:
        ok = db.finalize_student_result(roll)
        summary.append({"roll": roll, "submitted": ok})
    return {"message": f"Submitted {len(req.rolls)} student result(s).", "summary": summary}


@app.post("/results/submit/{roll}", tags=["Faculty Review"])
def submit_single_result(roll: str):
    ok = db.finalize_student_result(roll)
    if not ok:
        raise HTTPException(status_code=500, detail=f"Failed to finalize result for {roll}.")
    return {"roll": roll, "message": "Result submitted successfully."}


@app.post("/api/results/publish", tags=["Faculty Review"])
def publish_final_results(req: PublishResultsRequest, authorization: str = Header(None)):
    """
    Saves edited marks and teacher feedback to the grades table.
    Also normalizes roll number casing to UPPERCASE to prevent the
    case-mismatch bug (22Fa-044-CS stored in users vs 22FA-044-CS in grades).
    """
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token.")

        for student in req.results:
            # BUG FIX: Normalize roll to uppercase so it always matches grades table
            roll = student.studentId.upper().strip()

            for q in student.questionBreakdown:
                clean_qno = str(q.qNum).replace("Q", "").strip()
                update_data = {"marks_awarded": q.earned}
                if q.teacherFeedback:
                    update_data["faculty_feedback"] = q.teacherFeedback

                db.supabase.table("grades").update(update_data)\
                    .ilike("student_roll", roll)\
                    .eq("question_no", clean_qno)\
                    .execute()

        return {"message": "All grades and feedback successfully published!"}

    except Exception as e:
        print(f"❌ Error publishing grades: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# STUDENT DASHBOARD
# =========================================================
@app.get("/api/student/dashboard", tags=["Student"])
def get_student_dashboard(authorization: str = Header(None)):
    """
    BUG FIX: student_roll is now normalized to UPPERCASE before querying grades,
    preventing the case-mismatch where '22Fa-044-CS' (users table) didn't match
    '22FA-044-CS' (grades table), causing 0 results for some students.
    """
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token.")
        token = authorization.split(" ")[1]

        user_response = db.supabase.auth.get_user(token)
        user_id = user_response.user.id

        user_record = db.supabase.table("users").select("full_name, identifier").eq("id", user_id).execute()
        if not user_record.data:
            raise HTTPException(status_code=404, detail="Student record not found.")

        student_name = user_record.data[0].get("full_name", "Unknown Student")
        student_roll_raw = user_record.data[0].get("identifier", "Unknown Roll")

        # BUG FIX: Normalize to uppercase so it matches what OCR saved in grades table
        student_roll = student_roll_raw.upper().strip()

        # Fetch grades using case-insensitive match as extra safety
        grades_res = db.supabase.table("grades").select("*").ilike("student_roll", student_roll).execute()
        grades = grades_res.data

        question_ids = [g["question_id"] for g in grades if g.get("question_id")]

        assessments_dict = {}

        if question_ids:
            rubrics_res = db.supabase.table("rubrics").select("question_id, course, semester, assessment_name")\
                .in_("question_id", question_ids).execute()
            rubric_map = {r["question_id"]: r for r in rubrics_res.data}

            for g in grades:
                q_id = g.get("question_id")
                r_info = rubric_map.get(q_id, {})

                course = r_info.get("course", "Unknown Course")
                semester = r_info.get("semester", "Unknown Semester")
                assessment_name = r_info.get("assessment_name", "Unknown Assessment")

                a_key = f"{semester}_{course}_{assessment_name}"

                if a_key not in assessments_dict:
                    assessments_dict[a_key] = {
                        "id": a_key,
                        "semester": semester,
                        "course": course,
                        "courseCode": course,
                        "assessmentType": "Midterm" if "midterm" in assessment_name.lower() else "Final Term",
                        "assessmentName": assessment_name,
                        "datePublished": "Recently Graded",
                        "score": 0,
                        "maxScore": 0,
                        "aiFeedback": "AI grading complete. Please review the detailed breakdown.",
                        "teacherFeedback": "",
                        "questionBreakdown": [],
                        "status": "average"
                    }

                q_score = {
                    "qNum": g.get("question_no"),
                    "topic": f"Question {g.get('question_no')}",
                    "earned": g.get("marks_awarded", 0),
                    "max": g.get("max_marks", 0),
                    "feedback": g.get("feedback", ""),
                    "teacherFeedback": g.get("faculty_feedback", "")
                }

                assessments_dict[a_key]["questionBreakdown"].append(q_score)
                assessments_dict[a_key]["score"] += q_score["earned"]
                assessments_dict[a_key]["maxScore"] += q_score["max"]

                if q_score["teacherFeedback"]:
                    assessments_dict[a_key]["teacherFeedback"] = "Instructor has provided specific feedback on your answers."

        final_assessments = []
        for a in assessments_dict.values():
            percentage = (a["score"] / a["maxScore"] * 100) if a["maxScore"] > 0 else 0
            if percentage >= 80:
                a["status"] = "excellent"
            elif percentage >= 60:
                a["status"] = "average"
            else:
                a["status"] = "poor"
            final_assessments.append(a)

        return {
            "studentName": student_name,
            "studentRoll": student_roll_raw,  # Show original casing to student
            "assessments": final_assessments
        }

    except Exception as e:
        print(f"❌ Dashboard Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# DEBUG (remove before production)
# =========================================================
@app.get("/api/debug/student/{roll}", tags=["Debug"])
def debug_student(roll: str):
    users_res = db.supabase.table("users").select("full_name, identifier, email").ilike("identifier", roll).execute()
    grades_res = db.supabase.table("grades").select("student_roll, question_no, marks_awarded").execute()
    unique_rolls_in_grades = list(set(g["student_roll"] for g in grades_res.data))
    exact_grades = db.get_full_grade_details(roll)
    ilike_grades = db.supabase.table("grades").select("*").ilike("student_roll", roll).execute()
    return {
        "you_searched_for": roll,
        "users_table_match": users_res.data,
        "all_rolls_in_grades": unique_rolls_in_grades,
        "exact_match_grades_count": len(exact_grades),
        "ilike_match_grades_count": len(ilike_grades.data),
        "exact_grades_sample": exact_grades[:2] if exact_grades else [],
        "ilike_grades_sample": ilike_grades.data[:2] if ilike_grades.data else [],
    }
@app.get("/api/debug/exam-papers", tags=["Debug"])
def debug_exam_papers():
    res = db.supabase.table("exam_papers").select("*").execute()
    return {"exam_papers": res.data}
@app.get("/api/debug/rubric-sample", tags=["Debug"])
def debug_rubric_sample(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401)
    token = authorization.split(" ")[1]
    user_response = db.supabase.auth.get_user(token)
    faculty_id = user_response.user.id
    res = db.supabase.table("rubrics").select("id, question_id, question_no, assessment_name, course, semester")\
        .eq("faculty_id", faculty_id)\
        .eq("course", "Computer Architecture")\
        .limit(5).execute()
    return {"sample": res.data}

@app.get("/students/{roll}/answers", tags=["Results"])
def get_all_student_answers(roll: str, authorization: str = Header(None)):
    """Fetches all of a student's answer texts grouped by question number."""
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token.")

        # Normalize roll to uppercase to match what OCR saved
        roll_upper = roll.upper().strip()
        
        print(f"🔍 Fetching answers for roll: {roll} (normalized: {roll_upper})")

        res = db.supabase.table("student_answers")\
            .select("question_no, cleaned_text, raw_text")\
            .ilike("student_roll", roll_upper)\
            .order("question_no")\
            .execute()

        print(f"📊 Found {len(res.data) if res.data else 0} answer rows")

        if not res.data:
            # Debug: check what rolls actually exist
            all_rolls = db.supabase.table("student_answers")\
                .select("student_roll")\
                .execute()
            unique_rolls = list(set(r["student_roll"] for r in all_rolls.data)) if all_rolls.data else []
            print(f"⚠️ No answers found. Available rolls in DB: {unique_rolls}")
            return {"answers": [], "debug_rolls": unique_rolls}
        # Sort answers properly: numeric part first, then alpha part
# e.g. "1a" → (1, "a"), "1b" → (1, "b"), "2" → (2, "")

        def sort_key(row):

            qno = str(row.get("question_no", ""))
            digits = ''.join(filter(str.isdigit, qno))
            alpha = ''.join(filter(str.isalpha, qno))
            return (int(digits) if digits else 0, alpha)

        sorted_rows = sorted(res.data, key=sort_key)

        answers = []
        for row in sorted_rows:
            cleaned = row.get("cleaned_text", "")
            raw = row.get("raw_text", "")

            answer_text = cleaned if cleaned and str(cleaned).strip() else ""
            if not answer_text:
                if isinstance(raw, dict):
                    answer_text = raw.get("content", "")
                elif isinstance(raw, str):
                    answer_text = raw
            answer_text = answer_text or "No answer recorded."
            qno = str(row.get("question_no", ""))

    # Build display label: "1a" → "Question 1 - Part A", "2" → "Question 2"
            digits = ''.join(filter(str.isdigit, qno))
            alpha = ''.join(filter(str.isalpha, qno))
            if alpha:

                display_label = f"Question {digits} - Part {alpha.upper()}"
            else:

                display_label = f"Question {digits}"

            answers.append({

                "question_no": qno,
                "display_label": display_label,
                "answer_text": answer_text
    })
        #answers = []
        #for row in res.data:
            #cleaned = row.get("cleaned_text", "")
            #raw = row.get("raw_text", "")

            #answer_text = cleaned if cleaned and str(cleaned).strip() else ""
            #if not answer_text:
                #if isinstance(raw, dict):
                    #answer_text = raw.get("content", "")
                #elif isinstance(raw, str):
                    #answer_text = raw
            #answer_text = answer_text or "No answer recorded."
            #q_no = str(row.get("question_no", ""))

            # Check if the answer text contains subpart labels like "Part A:", "Part B:"
            # The grading pipeline stores them as "Part A: <text>\nPart B: <text>"
            #import re
            #subpart_pattern = re.compile(
               # r'Part\s+([A-Za-z0-9]+)\s*:\s*(.*?)(?=Part\s+[A-Za-z0-9]+\s*:|$)',
               # re.IGNORECASE | re.DOTALL
            #)
            #subpart_matches = subpart_pattern.findall(answer_text)

            #if subpart_matches:
                # This answer has subparts — emit one entry per subpart
                #for part_label, part_text in subpart_matches:
                   # part_text = part_text.strip()
                    #if part_text:
                       #answers.append({
                        #    "question_no": f"{q_no}{part_label.lower()}",
                        #    "answer_text": part_text
                        #})
            #else:


               # answers.append({
                #"question_no": str(row.get("question_no", "")),
               # "answer_text": answer_text or "No answer recorded."
           # })


        return {"answers": answers}

    except Exception as e:
        print(f"❌ Error fetching all student answers: {e}")
        raise HTTPException(status_code=500, detail=str(e))
@app.get("/api/debug/answer-text/{roll}", tags=["Debug"])
def debug_answer_text(roll: str):
    roll_upper = roll.upper().strip()
    res = db.supabase.table("student_answers")\
        .select("question_no, cleaned_text, raw_text")\
        .ilike("student_roll", roll_upper)\
        .execute()
    results = []
    for row in res.data:
        results.append({
            "question_no": row.get("question_no"),
            "cleaned_text_preview": str(row.get("cleaned_text", ""))[:300],
            "raw_text_preview": str(row.get("raw_text", ""))[:300]
        })
    return {"rows": results}

@app.post("/api/model-answer/save", tags=["Faculty"])
async def save_model_answer(
    assessment_name: str = Form(...),
    course: str = Form(...),
    semester: str = Form(...),
    question_no: str = Form(...),
    answer_text: str = Form(...),
    authorization: str = Header(None)
):
    """Saves a model answer for a specific question linked to an assessment."""
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token.")
        token = authorization.split(" ")[1]
        db.supabase.auth.get_user(token)

        print(f"📝 Saving model answer: assessment='{assessment_name}', course='{course}', semester='{semester}', Q{question_no}")

        # Step 1: Find any question_id for this assessment via rubrics table
        rubric_res = db.supabase.table("rubrics")\
            .select("question_id")\
            .eq("assessment_name", assessment_name)\
            .eq("course", course)\
            .eq("semester", semester)\
            .limit(1)\
            .execute()

        if not rubric_res or not rubric_res.data or len(rubric_res.data) == 0:
            raise HTTPException(
                status_code=404,
                detail=f"No rubric found for '{assessment_name}' ({course}, {semester}). Save the rubric first."
            )

        any_question_id = rubric_res.data[0]["question_id"]
        print(f"🔍 Found question_id from rubric: {any_question_id}")

        # Step 2: Get paper_id from that question — use limit(1) NOT maybe_single()
        paper_res = db.supabase.table("questions")\
            .select("paper_id")\
            .eq("id", any_question_id)\
            .limit(1)\
            .execute()

        if not paper_res or not paper_res.data or len(paper_res.data) == 0:
            raise HTTPException(status_code=404, detail="Could not find the exam paper for this assessment.")

        paper_id = paper_res.data[0]["paper_id"]
        print(f"🔍 Found paper_id: {paper_id}")

        # Step 3: Find the specific question by question_no under this paper
        # Use limit(1) to avoid maybe_single() None issue
        q_res = db.supabase.table("questions")\
            .select("id, question_no")\
            .eq("paper_id", paper_id)\
            .eq("question_no", question_no)\
            .limit(1)\
            .execute()
        if not q_res or not q_res.data:
            q_res = db.supabase.table("questions")\
            .select("id, question_no")\
            .eq("paper_id", paper_id)\
            .eq("question_no", f"Q{question_no}")\
            .limit(1)\
            .execute()

        if not q_res or not q_res.data or len(q_res.data) == 0:
            # Fallback: try to find any question with this number under this paper
            # (in case question_no is stored differently)
            print(f"⚠️ Exact match not found for Q{question_no}, trying all questions for paper...")
            all_q_res = db.supabase.table("questions")\
                .select("id, question_no")\
                .eq("paper_id", paper_id)\
                .execute()

            print(f"📋 All questions for this paper: {[q.get('question_no') for q in (all_q_res.data or [])]}")

            matched_q_id = None
            if all_q_res and all_q_res.data:
                for q in all_q_res.data:
                    stored_qno = str(q.get("question_no", "")).strip()
                    incoming_qno = str(question_no).strip()
                    stored_normalized = stored_qno.lstrip('Qq').strip()
                    incoming_normalized = incoming_qno.lstrip('Qq').strip()
    
                    if stored_normalized == incoming_normalized or stored_qno == incoming_qno:
                        matched_q_id = q["id"]
                        break
                    #if stored_qno == incoming_qno:
                        #matched_q_id = q["id"]
                        #break
        
            if not matched_q_id:
                # Parse incoming question_no into digits + alpha parts
                incoming_normalized = str(question_no).lstrip('Qq').strip()
                parent_qno = ''.join(filter(str.isdigit, incoming_normalized))
                part_label = ''.join(filter(str.isalpha, incoming_normalized)).lower()

                if part_label:
                    # It's a subpart like 1a, 1b — try matching digits+alpha in question_no
                    for q in all_q_res.data:
                        stored_qno = str(q.get("question_no", "")).strip()
                        stored_normalized = stored_qno.lstrip('Qq').strip()
                        stored_digits = ''.join(filter(str.isdigit, stored_normalized))
                        stored_alpha = ''.join(filter(str.isalpha, stored_normalized)).lower()

                        if stored_digits == parent_qno and stored_alpha == part_label:
                            matched_q_id = q["id"]
                            print(f"✅ Matched subpart via digits+label: Q{stored_qno} for input Q{question_no}")
                            break

                    # Last resort: match by part_label column in questions table
                    if not matched_q_id:
                        part_label_res = db.supabase.table("questions")\
                            .select("id, question_no, part_label")\
                            .eq("paper_id", paper_id)\
                            .execute()

                        if part_label_res and part_label_res.data:
                            for q in part_label_res.data:
                                q_part = str(q.get("part_label") or "").lower().strip()
                                q_digits = ''.join(filter(str.isdigit, str(q.get("question_no", ""))))
                                if q_digits == parent_qno and q_part == part_label:
                                    matched_q_id = q["id"]
                                    print(f"✅ Matched via part_label column: {q}")
                                    break

            if not matched_q_id:
                raise HTTPException(
                    status_code=404,
                    detail=f"Question '{question_no}' not found under assessment '{assessment_name}'. "
                           f"Available questions: {[str(q.get('question_no')) for q in (all_q_res.data or [])]}"
                )
      
      
            
        else:
            matched_q_id = q_res.data[0]["id"]

        print(f"✅ Matched question_id: {matched_q_id} for Q{question_no}")

        # Step 4: Delete old model answer for this question if it exists
        try:
            db.supabase.table("model_answers")\
                .delete()\
                .eq("question_id", matched_q_id)\
                .execute()
            print(f"🗑️ Cleared old model answer for question_id: {matched_q_id}")
        except Exception as del_err:
            print(f"⚠️ Could not delete old model answer (may not exist): {del_err}")

        # Step 5: Insert new model answer
        #try:
            #q_no_int = int(question_no)
        #except (ValueError, TypeError):
            #q_no_int = 0
        #try:

    # Strip Q prefix before converting to int
            #clean_for_int = str(question_no).lstrip('Qq').strip()
            #q_no_int = int(clean_for_int)
        #except (ValueError, TypeError):
            #q_no_int = 0
        try:
            # Strip Q prefix then extract only the digits for the int column
            # e.g. "1a" → digits="1", alpha="a" → store as "1a" string form
            # The question_no column stores int so we only store the numeric part
            clean_for_int = str(question_no).lstrip('Qq').strip()
            digits_only = ''.join(filter(str.isdigit, clean_for_int))
            q_no_int = int(digits_only) if digits_only else 0
        except (ValueError, TypeError):
            q_no_int = 0
        insert_data = {
            "id": str(uuid.uuid4()),
            "question_id": matched_q_id,
            "question_no": q_no_int,
            "answer_text": answer_text,
            "assessment_name": assessment_name,
            "course": course,           # ← ADD
            "semester": semester,
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        insert_res = db.supabase.table("model_answers").insert(insert_data).execute()

        if not insert_res or not insert_res.data:
            print("⚠️ Insert returned no data but may have succeeded (204 response)")

        print(f"✅ Saved model answer for Q{question_no} of '{assessment_name}'")
        return {
            "message": f"Model answer for Q{question_no} saved successfully.",
            "question_id": matched_q_id
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Save Model Answer Error: {e}")
        import traceback
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))
@app.get("/api/model-answers/saved-assessments", tags=["Faculty"])
def get_assessments_with_model_answers(authorization: str = Header(None)):
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token.")
        token = authorization.split(" ")[1]
        db.supabase.auth.get_user(token)

        # Step 1: Get all model answers
        ma_res = db.supabase.table("model_answers")\
            .select("question_id, assessment_name,course, semester")\
            .execute()

        if not ma_res or not ma_res.data:
            return {"assessments": []}

        print(f"🟢 Found {len(ma_res.data)} model answer rows")

        # Step 2: Get unique question_ids
        question_ids = list(set(
            r["question_id"] for r in ma_res.data if r.get("question_id")
        ))
        if not question_ids:
            return {"assessments": []}

        # Step 3: Get paper_id for each question
        q_res = db.supabase.table("questions")\
            .select("id, paper_id")\
            .in_("id", question_ids)\
            .execute()

        if not q_res or not q_res.data:
            return {"assessments": []}

        q_to_paper = {q["id"]: q["paper_id"] for q in q_res.data}
        paper_to_info = {}
        for r in ma_res.data:
            qid = r.get("question_id")
            pid = q_to_paper.get(qid)
            if pid and pid not in paper_to_info:
                paper_to_info[pid] = {
                    "paper_id": pid,
                    "course": r.get("course") or "Unknown",
                    "semester": r.get("semester") or "Unknown",
                    "assessmentName": r.get("assessment_name") or "Unknown"
                }
        assessments = list(paper_to_info.values())
        print(f"✅ Returning {len(assessments)} assessments with model answers: {assessments}")
        return {"assessments": assessments}

    except Exception as e:
        print(f"❌ Error fetching assessments with model answers: {e}")
        import traceback
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))






#@app.get("/api/model-answers/{paper_id}", tags=["Faculty"])
#def get_model_answers_for_assessment(paper_id: str, authorization: str = Header(None)):
    #try:
        #if not authorization or not authorization.startswith("Bearer "):
            #raise HTTPException(status_code=401, detail="Missing token.")
        #token = authorization.split(" ")[1]
        #db.supabase.auth.get_user(token)

        # Get questions for this paper
        #q_res = db.supabase.table("questions").select("id, question_no").eq("paper_id", paper_id).execute()
        #if not q_res.data:
            #return {"model_answers": []}

        #model_answers = []
        #for q in q_res.data:
            #ma = db.supabase.table("model_answers").select("id, question_no, answer_text") \
                #.eq("question_id", q["id"]).maybe_single().execute()
            #if ma.data:
                #model_answers.append({
                 #   "id": ma.data.get("id", ""),
                 #   "question_no": ma.data.get("question_no", q["question_no"]),
                  #  "answer_text": ma.data.get("answer_text", "")
                #})

        #model_answers.sort(key=lambda x: (
         #   int(''.join(filter(str.isdigit, str(x["question_no"])))) if ''.join(filter(str.isdigit, str(x["question_no"]))) else 0,
          #  ''.join(filter(str.isalpha, str(x["question_no"])))
        #))
        #return {"model_answers": model_answers}

   # except Exception as e:
     #   raise HTTPException(status_code=500, detail=str(e))
@app.get("/api/model-answers/{paper_id}", tags=["Faculty"])
def get_model_answers_for_assessment(paper_id: str, authorization: str = Header(None)):
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token.")
        token = authorization.split(" ")[1]
        db.supabase.auth.get_user(token)

        # Get all questions for this paper (include part_label for subparts)
        q_res = db.supabase.table("questions")\
            .select("id, question_no, part_label, is_subpart")\
            .eq("paper_id", paper_id)\
            .execute()

        if not q_res.data:
            return {"model_answers": []}

        question_ids = [q["id"] for q in q_res.data]

        # Bulk fetch all model answers for these questions — no maybe_single()
        ma_res = db.supabase.table("model_answers")\
            .select("id, question_id, question_no, answer_text, assessment_name")\
            .in_("question_id", question_ids)\
            .execute()

        # Build question_id → question info map
        q_info_map = {
            q["id"]: {
                "question_no": str(q.get("question_no", "")),
                "part_label": str(q.get("part_label") or "").lower().strip(),
                "is_subpart": q.get("is_subpart", False)
            }
            for q in q_res.data
        }

        model_answers = []
        for ma in (ma_res.data or []):
            q_id = ma.get("question_id")
            q_info = q_info_map.get(q_id, {})
            q_no_raw = q_info.get("question_no", "")
            part_label = q_info.get("part_label", "")
            is_subpart = q_info.get("is_subpart", False)

            # Build a human-readable display label
            # e.g. subpart Q1 + part_label "a" → "1a"
            if is_subpart and part_label:
                # Strip any Q prefix from question_no digits
                digits = ''.join(filter(str.isdigit, q_no_raw))
                display_qno = f"{digits}{part_label}"
            else:
                display_qno = ''.join(filter(str.isdigit, q_no_raw)) or q_no_raw

            model_answers.append({
                "id": ma.get("id", ""),
                "question_no": display_qno,
                "answer_text": ma.get("answer_text", "")
            })

        # Sort: numeric part first, then alpha part (1a before 1b, 1 before 2)
        def sort_key(x):
            qno = str(x["question_no"])
            digits = ''.join(filter(str.isdigit, qno))
            alpha = ''.join(filter(str.isalpha, qno))
            return (int(digits) if digits else 0, alpha)

        model_answers.sort(key=sort_key)
        print(f"✅ Returning {len(model_answers)} model answers for paper {paper_id}")
        return {"model_answers": model_answers}

    except Exception as e:
        print(f"❌ Error fetching model answers: {e}")
        import traceback
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))
@app.delete("/api/model-answers/{paper_id}", tags=["Faculty"])
def delete_model_answers_for_assessment(paper_id: str, authorization: str = Header(None)):
    try:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing token.")
        token = authorization.split(" ")[1]
        db.supabase.auth.get_user(token)

        q_res = db.supabase.table("questions").select("id").eq("paper_id", paper_id).execute()
        if not q_res.data:
            return {"message": "No questions found, nothing to delete."}

        q_ids = [q["id"] for q in q_res.data]
        db.supabase.table("model_answers").delete().in_("question_id", q_ids).execute()
        print(f"✅ Deleted model answers for paper_id: {paper_id}")
        return {"message": "Model answers deleted successfully.", "paper_id": paper_id}

    except Exception as e:
        print(f"❌ Delete Model Answers Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))