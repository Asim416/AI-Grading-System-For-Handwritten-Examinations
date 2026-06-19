from supabase import create_client
from datetime import datetime, timezone
import uuid


class DBManager:

    def __init__(self, url, service_key):
        self.supabase = create_client(url, service_key)

    # =========================================================
    # 0A. COURSE MANAGEMENT (NEW – OBE)
    # =========================================================

    def create_course(self, course_name: str, course_code: str) -> str | None:
        """Creates a course record and returns its UUID."""
        course_id = str(uuid.uuid4())
        try:
            self.supabase.table("courses").insert({
                "id":          course_id,
                "course_name": course_name,
                "course_code": course_code,
            }).execute()
            return course_id
        except Exception as e:
            print(f"❌ Error creating course: {e}")
            return None

    def get_all_courses(self) -> list:
        try:
            res = self.supabase.table("courses").select("*").order("created_at", desc=True).execute()
            return res.data if res.data else []
        except Exception as e:
            print(f"❌ Error fetching courses: {e}")
            return []

    def get_course_by_id(self, course_id: str) -> dict | None:
        try:
            res = self.supabase.table("courses").select("*").eq("id", str(course_id)).maybe_single().execute()
            return res.data
        except Exception as e:
            print(f"❌ Error fetching course: {e}")
            return None

    # =========================================================
    # 0B. CLO MANAGEMENT (NEW – OBE)
    # =========================================================

    def save_clo(self, course_id: str, clo_no: int, description: str, cognitive_level: str) -> str | None:
        """Insert a single CLO row and return its UUID."""
        clo_id = str(uuid.uuid4())
        try:
            self.supabase.table("clos").insert({
                "id":              clo_id,
                "course_id":       str(course_id),
                "clo_no":          int(clo_no),
                "description":     description,
                "cognitive_level": cognitive_level,
            }).execute()
            return clo_id
        except Exception as e:
            print(f"❌ Error saving CLO: {e}")
            return None

    def save_clos_batch(self, course_id: str, clos: list) -> dict:
        """
        Saves a list of CLOs for a course and returns a mapping:
            { clo_no (int) → clo_id (uuid str) }
        Each item in clos: { clo_no, description, cognitive_level }
        """
        mapping = {}
        for c in clos:
            clo_id = self.save_clo(
                course_id     = course_id,
                clo_no        = int(c["clo_no"]),
                description   = c["description"],
                cognitive_level = c.get("cognitive_level", "C1"),
            )
            if clo_id:
                mapping[int(c["clo_no"])] = clo_id
        return mapping

    def get_clos_by_course(self, course_id: str) -> list:
        try:
            res = self.supabase.table("clos").select("*").eq("course_id", str(course_id)).order("clo_no").execute()
            return res.data if res.data else []
        except Exception as e:
            print(f"❌ Error fetching CLOs: {e}")
            return []

    def get_clo_by_id(self, clo_id: str) -> dict | None:
        try:
            res = self.supabase.table("clos").select("*").eq("id", str(clo_id)).maybe_single().execute()
            return res.data
        except Exception as e:
            print(f"❌ Error fetching CLO: {e}")
            return None

    def delete_clos_by_course(self, course_id: str):
        """Removes all CLOs for a course (used before re-upload)."""
        try:
            # Delete CLO-PLO mappings first (FK constraint)
            clo_res = self.supabase.table("clos").select("id").eq("course_id", str(course_id)).execute()
            if clo_res.data:
                ids = [c["id"] for c in clo_res.data]
                self.supabase.table("clo_plo_mapping").delete().in_("clo_id", ids).execute()
            self.supabase.table("clos").delete().eq("course_id", str(course_id)).execute()
        except Exception as e:
            print(f"❌ Error deleting CLOs: {e}")

    # =========================================================
    # 0C. PLO MANAGEMENT (NEW – OBE)
    # =========================================================

    def save_plo(self, course_id: str, plo_no: int, description: str, level_of_emphasis: int = 1) -> str | None:
        """Insert a single PLO row and return its UUID."""
        plo_id = str(uuid.uuid4())
        try:
            self.supabase.table("plos").insert({
                "id":                plo_id,
                "course_id":         str(course_id),
                "plo_no":            int(plo_no),
                "description":       description,
                "level_of_emphasis": int(level_of_emphasis),
            }).execute()
            return plo_id
        except Exception as e:
            print(f"❌ Error saving PLO: {e}")
            return None

    def save_plos_batch(self, course_id: str, plos: list) -> dict:
        """
        Saves a list of PLOs and returns a mapping:
            { plo_no (int) → plo_id (uuid str) }
        """
        mapping = {}
        for p in plos:
            plo_id = self.save_plo(
                course_id        = course_id,
                plo_no           = int(p["plo_no"]),
                description      = p["description"],
                level_of_emphasis= int(p.get("level_of_emphasis", 1)),
            )
            if plo_id:
                mapping[int(p["plo_no"])] = plo_id
        return mapping

    def get_plos_by_course(self, course_id: str) -> list:
        try:
            res = self.supabase.table("plos").select("*").eq("course_id", str(course_id)).order("plo_no").execute()
            return res.data if res.data else []
        except Exception as e:
            print(f"❌ Error fetching PLOs: {e}")
            return []

    def delete_plos_by_course(self, course_id: str):
        """Removes all PLOs for a course (used before re-upload)."""
        try:
            self.supabase.table("clo_plo_mapping").delete().in_(
                "plo_id",
                [p["id"] for p in (self.supabase.table("plos").select("id").eq("course_id", str(course_id)).execute().data or [])]
            ).execute()
            self.supabase.table("plos").delete().eq("course_id", str(course_id)).execute()
        except Exception as e:
            print(f"❌ Error deleting PLOs: {e}")

    # =========================================================
    # 0D. CLO-PLO MAPPING (NEW – OBE)
    # =========================================================

    def save_clo_plo_mapping(self, clo_id: str, plo_id: str):
        try:
            self.supabase.table("clo_plo_mapping").insert({
                "id":     str(uuid.uuid4()),
                "clo_id": str(clo_id),
                "plo_id": str(plo_id),
            }).execute()
        except Exception as e:
            print(f"❌ Error saving CLO-PLO mapping: {e}")

    def save_clo_plo_mappings_batch(self, clo_no_to_id: dict, plo_no_to_id: dict, mappings: list):
        """
        Saves all CLO→PLO mappings from extracted document.
        mappings: [ {clo_no, plo_no}, … ]
        clo_no_to_id / plo_no_to_id: { int → uuid str }
        """
        for m in mappings:
            clo_id = clo_no_to_id.get(int(m["clo_no"]))
            plo_id = plo_no_to_id.get(int(m["plo_no"]))
            if clo_id and plo_id:
                self.save_clo_plo_mapping(clo_id, plo_id)

    def get_plos_for_clo(self, clo_id: str) -> list:
        """Returns all PLOs mapped to a given CLO."""
        try:
            res = self.supabase.table("clo_plo_mapping")\
                .select("plo_id")\
                .eq("clo_id", str(clo_id))\
                .execute()
            if not res.data:
                return []
            plo_ids = [r["plo_id"] for r in res.data]
            plo_res = self.supabase.table("plos").select("*").in_("id", plo_ids).execute()
            return plo_res.data if plo_res.data else []
        except Exception as e:
            print(f"❌ Error fetching PLOs for CLO: {e}")
            return []

    # =========================================================
    # 0E. CLO/PLO ATTAINMENT CALCULATION (NEW – OBE)
    # =========================================================

    def get_clo_attainment(self, roll: str, paper_id: str) -> dict:
        """
        Calculates CLO and PLO attainment percentages for one student on one paper.

        Returns:
            {
              "clo_attainment": [
                {clo_no, description, cognitive_level, awarded_marks, total_marks, attainment_pct}
              ],
              "plo_attainment": [
                {plo_no, description, level_of_emphasis, emphasis_label,
                 awarded_marks, total_marks, attainment_pct, passed}
              ]
            }
        """
        try:
            # All gradeable questions for this paper with their CLO
            q_res = self.supabase.table("questions")\
                .select("id, question_no, max_marks, clo_id, is_subpart, parent_question_id")\
                .eq("paper_id", str(paper_id))\
                .execute()
            all_qs = q_res.data or []

            # Filter to gradeable (same logic as get_gradeable_questions_by_paper)
            parent_ids_with_subs = {
                str(q["parent_question_id"])
                for q in all_qs
                if q.get("is_subpart") and q.get("parent_question_id")
            }
            gradeable = [
                q for q in all_qs
                if q.get("is_subpart") or str(q["id"]) not in parent_ids_with_subs
            ]

            # All grades for this student
            g_res = self.supabase.table("grades")\
                .select("question_id, marks_awarded")\
                .eq("student_roll", roll)\
                .execute()
            grade_map = {str(g["question_id"]): float(g.get("marks_awarded", 0)) for g in (g_res.data or [])}

            # Aggregate by CLO
            clo_buckets: dict = {}
            for q in gradeable:
                clo_id = q.get("clo_id")
                if not clo_id:
                    continue
                clo_id = str(clo_id)
                if clo_id not in clo_buckets:
                    clo_buckets[clo_id] = {"awarded": 0.0, "total": 0.0}
                clo_buckets[clo_id]["total"]   += float(q.get("max_marks", 0))
                clo_buckets[clo_id]["awarded"] += grade_map.get(str(q["id"]), 0.0)

            # Fetch CLO details
            clo_attainment = []
            for clo_id, bucket in clo_buckets.items():
                clo = self.get_clo_by_id(clo_id) or {}
                pct = (bucket["awarded"] / bucket["total"] * 100) if bucket["total"] > 0 else 0
                clo_attainment.append({
                    "clo_id":          clo_id,
                    "clo_no":          clo.get("clo_no"),
                    "description":     clo.get("description", ""),
                    "cognitive_level": clo.get("cognitive_level", ""),
                    "awarded_marks":   bucket["awarded"],
                    "total_marks":     bucket["total"],
                    "attainment_pct":  round(pct, 1),
                })
            clo_attainment.sort(key=lambda x: x.get("clo_no") or 0)

            # Aggregate by PLO
            plo_buckets: dict = {}
            for item in clo_attainment:
                plos = self.get_plos_for_clo(item["clo_id"])
                for plo in plos:
                    pid = str(plo["id"])
                    if pid not in plo_buckets:
                        plo_buckets[pid] = {
                            "plo":     plo,
                            "awarded": 0.0,
                            "total":   0.0,
                        }
                    plo_buckets[pid]["awarded"] += item["awarded_marks"]
                    plo_buckets[pid]["total"]   += item["total_marks"]

            emphasis_labels = {1: "High", 2: "Medium", 3: "Low"}
            plo_attainment = []
            for pid, bucket in plo_buckets.items():
                plo = bucket["plo"]
                emp = int(plo.get("level_of_emphasis", 1))
                pct = (bucket["awarded"] / bucket["total"] * 100) if bucket["total"] > 0 else 0
                plo_attainment.append({
                    "plo_no":           plo.get("plo_no"),
                    "description":      plo.get("description", ""),
                    "level_of_emphasis":emp,
                    "emphasis_label":   emphasis_labels.get(emp, "High"),
                    "awarded_marks":    bucket["awarded"],
                    "total_marks":      bucket["total"],
                    "attainment_pct":   round(pct, 1),
                    "passed":           pct >= 50,
                })
            plo_attainment.sort(key=lambda x: x.get("plo_no") or 0)

            return {"clo_attainment": clo_attainment, "plo_attainment": plo_attainment}

        except Exception as e:
            print(f"❌ Error calculating CLO attainment: {e}")
            return {"clo_attainment": [], "plo_attainment": []}

    # =========================================================
    # 0F. EXAM PAPER MANAGEMENT (updated to support exam_type & course_id)
    # =========================================================

    def create_exam_paper(self, course_name: str, course_code: str = "",
                          exam_type: str = "quiz", course_id: str = None) -> str | None:
        """Creates an exam paper and returns its UUID."""
        paper_id = str(uuid.uuid4())
        data = {
            "id":          paper_id,
            "course_name": course_name,
            "course_code": course_code or "",
            "exam_type":   exam_type,
        }
        if course_id:
            data["course_id"] = str(course_id)
        try:
            self.supabase.table("exam_papers").insert(data).execute()
            return paper_id
        except Exception as e:
            if "204" not in str(e):
                print(f"❌ Error creating exam paper: {e}")
                raise e
            return paper_id

    def get_all_exam_papers(self) -> list:
        try:
            res = self.supabase.table("exam_papers").select("*").order("created_at", desc=True).execute()
            return res.data if res.data else []
        except Exception as e:
            print(f"❌ Error fetching exam papers: {e}")
            return []

    def get_questions_by_paper(self, paper_id: str) -> list:
        try:
            res = self.supabase.table("questions").select("*").eq("paper_id", str(paper_id)).execute()
            return res.data if res.data else []
        except Exception as e:
            print(f"❌ Error fetching questions by paper: {e}")
            return []

    def get_parent_questions_by_paper(self, paper_id: str) -> list:
        try:
            res = self.supabase.table("questions").select("*")\
                .eq("paper_id", str(paper_id))\
                .eq("is_subpart", False)\
                .execute()
            return res.data if res.data else []
        except Exception as e:
            print(f"❌ Error fetching parent questions: {e}")
            return []

    def get_subparts_by_parent(self, parent_question_id: str) -> list:
        try:
            res = self.supabase.table("questions").select("*")\
                .eq("parent_question_id", str(parent_question_id))\
                .order("part_label")\
                .execute()
            return res.data if res.data else []
        except Exception as e:
            print(f"❌ Error fetching subparts: {e}")
            return []

    def get_gradeable_questions_by_paper(self, paper_id: str) -> list:
        """
        Returns only leaf questions:
          - Sub-parts of a parent question, OR
          - Standalone questions that have no sub-parts.
        Prevents double-counting parent + sub-part marks.
        """
        try:
            all_questions = self.supabase.table("questions").select("*")\
                .eq("paper_id", str(paper_id)).execute()
            all_qs = all_questions.data if all_questions.data else []

            parent_ids_with_subparts = {
                str(q["parent_question_id"])
                for q in all_qs
                if q.get("is_subpart") and q.get("parent_question_id")
            }

            gradeable = [
                q for q in all_qs
                if q.get("is_subpart") or str(q["id"]) not in parent_ids_with_subparts
            ]

            # Attach model answer to each gradeable question
            for q in gradeable:
                try:
                    ma_res = self.supabase.table("model_answers")\
                        .select("answer_text")\
                        .eq("question_id", q["id"])\
                        .limit(1)\
                        .execute()
                    q["model_answer"] = ma_res.data[0]["answer_text"] if ma_res.data else ""
                except Exception:
                    q["model_answer"] = ""

            return gradeable
        except Exception as e:
            print(f"❌ Error fetching gradeable questions: {e}")
            return []

    # =========================================================
    # 1. QUESTION MANAGEMENT
    # =========================================================

    def save_question(self, question_no, question_text, max_marks,
                      paper_id=None, parent_question_id=None,
                      part_label=None, is_subpart=False,
                      clo_id=None) -> str:
        """
        Saves a question. Generates UUID in Python to avoid Supabase 204-crash.
        New: accepts clo_id for OBE linking.
        """
        question_id = str(uuid.uuid4())
        data = {
            "id":                question_id,
            "question_no":       int(question_no),
            "question_text":     question_text,
            "max_marks":         float(max_marks),
            "paper_id":          str(paper_id) if paper_id else None,
            "parent_question_id":str(parent_question_id) if parent_question_id else None,
            "part_label":        part_label if part_label else None,
            "is_subpart":        is_subpart,
            "clo_id":            str(clo_id) if clo_id else None,
        }
        try:
            self.supabase.table("questions").insert(data).execute()
        except Exception as e:
            if "204" not in str(e):
                print(f"❌ Error saving question: {e}")
                raise e
        return question_id

    def get_question_by_no(self, question_no):
        try:
            q_int = int(question_no)
        except ValueError:
            return None
        try:
            res = self.supabase.table("questions").select("*")\
                .eq("question_no", q_int)\
                .order("created_at", desc=True)\
                .limit(1).maybe_single().execute()
            return res.data
        except Exception as e:
            print(f"❌ Error fetching question: {e}")
            return None

    def get_question_text(self, question_no):
        try:
            res = self.supabase.table("questions").select("question_text")\
                .eq("question_no", int(question_no)).limit(1).maybe_single().execute()
            return res.data["question_text"] if res.data else None
        except:
            return None

    def get_all_questions(self):
        try:
            res = self.supabase.table("questions")\
                .select("question_no, question_text, max_marks").execute()
            return res.data
        except:
            return []

    def get_question_by_id(self, question_id):
        try:
            res = self.supabase.table("questions").select("*")\
                .eq("id", question_id).maybe_single().execute()
            return res.data
        except Exception as e:
            print(f"❌ Error fetching question by ID: {e}")
            return None

    def get_questions(self):
        try:
            response = self.supabase.table("questions").select("*").execute()
            return response.data if response.data else []
        except Exception as e:
            print(f"❌ Error fetching questions: {e}")
            return []

    def get_question_id_map(self):
        try:
            res = self.supabase.table("questions").select("id, question_no").execute()
            return {str(item['question_no']): item['id'] for item in res.data}
        except Exception as e:
            print(f"❌ Error fetching question map: {e}")
            return {}

    # =========================================================
    # 2. RUBRIC MANAGEMENT
    # =========================================================

    def save_rubric_criteria(self, question_id, criteria):
        rows = []
        for c in criteria:
            rows.append({
                "id":                     str(uuid.uuid4()),
                "question_id":            str(question_id),
                "criterion":              c["criterion"],
                "details":                c.get("details", ""),
                "max_marks_of_criterion": float(c["max_marks"]),
                "required":               c.get("required", True),
            })
        if rows:
            try:
                self.supabase.table("rubrics").insert(rows).execute()
            except Exception as e:
                if "204" not in str(e):
                    print(f"❌ Error saving rubric: {e}")
                    raise e

    def get_rubric_for_question(self, question_id):
        try:
            res = self.supabase.table("rubrics")\
                .select("criterion, details, max_marks_of_criterion, required")\
                .eq("question_id", str(question_id)).execute()
            return res.data if res.data else []
        except:
            return []

    def get_rubric(self, question_id):
        return self.get_rubric_for_question(question_id)

    # =========================================================
    # 3. MODEL ANSWERS
    # =========================================================

    def save_model_answer(self, question_id, question_no, answer_text,
                          course="", semester="", assessment_name=""):
        if not answer_text or not answer_text.strip():
            return
        try:
            q_num_int = int(question_no)
        except ValueError:
            print("❌ question_no must be int.")
            return
        data = {
            "question_id":     str(question_id),
            "question_no":     q_num_int,
            "answer_text":     answer_text,
            "course":          course,
            "semester":        semester,
            "assessment_name": assessment_name,
            "created_at":      datetime.now(timezone.utc).isoformat(),
        }
        try:
            self.supabase.table("model_answers").insert(data).execute()
        except Exception as e:
            if "204" not in str(e):
                print(f"❌ DB Error (Model Answer): {e}")

    def get_model_answer(self, question_no):
        try:
            clean_q_no = int(question_no)
        except (ValueError, TypeError):
            clean_q_no = question_no
        try:
            response = self.supabase.table("model_answers")\
                .select("answer_text").eq("question_no", clean_q_no)\
                .maybe_single().execute()
            if response and response.data:
                return response.data.get("answer_text")
            return ""
        except Exception as e:
            print(f"⚠️ Error fetching model answer: {e}")
            return ""

    # =========================================================
    # 4. STUDENT ANSWERS
    # =========================================================

    def save_student_answer(self, roll, qno, raw_text, cleaned_text,
                            question_id=None, student_name=None):
        try:
            if question_id:
                self.supabase.table("student_answers").delete()\
                    .eq("student_roll", roll)\
                    .eq("question_id", str(question_id)).execute()
        except Exception as e:
            print(f"⚠️ Could not clear old answer for {roll} Q{qno}: {e}")

        try:
            raw_text_json = {"content": raw_text} if isinstance(raw_text, str) else raw_text
            data = {
                "id":           str(uuid.uuid4()),
                "student_roll": roll,
                "question_no":  str(qno),
                "raw_text":     raw_text_json,
                "cleaned_text": cleaned_text,
            }
            if question_id:
                data["question_id"] = str(question_id)
            if student_name:
                data["student_name"] = student_name
            self.supabase.table("student_answers").insert(data).execute()
        except Exception as e:
            if "204" not in str(e):
                print(f"❌ Error saving student answer: {e}")

    def get_student_answers_by_roll(self, roll):
        try:
            res = self.supabase.table("student_answers")\
                .select("question_id, question_no, cleaned_text, raw_text")\
                .eq("student_roll", roll).execute()
            if not res.data:
                return []
            answers = []
            for r in res.data:
                text = r.get("cleaned_text")
                if not text or str(text).strip() == "":
                    raw = r.get("raw_text")
                    if isinstance(raw, dict):
                        text = raw.get("content", "")
                    elif isinstance(raw, str):
                        text = raw
                    else:
                        text = str(raw or "")
                answers.append({
                    "question_id": r.get("question_id"),
                    "question_no": str(r.get("question_no")),
                    "cleaned_text": text,
                })
            return answers
        except Exception as e:
            print(f"❌ Error fetching answers: {e}")
            return []

    def get_students(self):
        try:
            res = self.supabase.table("student_answers").select("student_roll").execute()
            if not res.data:
                return []
            return list(set(r.get("student_roll") for r in res.data if r))
        except Exception as e:
            print(f"❌ Error getting students: {e}")
            return []

    # =========================================================
    # 5. GRADING & RESULTS
    # =========================================================

    def save_grade(self, student_roll: str, question_no: str,
                   marks_awarded: float, max_marks: float,
                   feedback: str, auto_graded: bool = True,
                   question_id: str = None, faculty_feedback: str = None):
        """Saves a grade row, deleting any prior row for the same student+question."""
        try:
            if question_id:
                self.supabase.table("grades").delete()\
                    .eq("student_roll", student_roll)\
                    .eq("question_id", str(question_id)).execute()
        except Exception as e:
            print(f"⚠️ Could not clear old grade: {e}")

        data = {
            "id":             str(uuid.uuid4()),
            "student_roll":   student_roll,
            "question_no":    str(question_no),
            "marks_awarded":  float(marks_awarded),
            "max_marks":      float(max_marks),
            "feedback":       feedback,
            "auto_graded":    auto_graded,
            "question_id":    str(question_id) if question_id else None,
            "faculty_feedback": faculty_feedback,
        }
        try:
            self.supabase.table("grades").insert(data).execute()
        except Exception as e:
            if "204" not in str(e):
                print(f"❌ Error saving grade: {e}")

    def get_student_score_summary(self, roll_number):
        try:
            res = self.supabase.table("grades")\
                .select("question_no, marks_awarded, max_marks")\
                .eq("student_roll", roll_number).execute()
            return res.data
        except Exception as e:
            print(f"❌ Error fetching marks: {e}")
            return []

    def get_student_results(self, roll_number):
        try:
            res = self.supabase.table("grades")\
                .select("question_no, marks_awarded, max_marks, feedback")\
                .eq("student_roll", roll_number).order("question_no").execute()
            return res.data
        except Exception as e:
            print(f"❌ Error fetching results: {e}")
            return []

    def get_full_grade_details(self, roll: str) -> list:
        try:
            res = self.supabase.table("grades")\
                .select("id, question_no, marks_awarded, max_marks, feedback, faculty_feedback, question_id")\
                .ilike("student_roll", roll).order("question_no").execute()
            return res.data if res.data else []
        except Exception as e:
            print(f"❌ Error fetching full grade details: {e}")
            return []

    def update_grade(self, grade_id: str, marks_awarded: float, faculty_feedback: str) -> bool:
        try:
            self.supabase.table("grades").update({
                "marks_awarded":   float(marks_awarded),
                "faculty_feedback":faculty_feedback or "",
            }).eq("id", grade_id).execute()
            return True
        except Exception as e:
            print(f"❌ Error updating grade {grade_id}: {e}")
            return False

    def finalize_student_result(self, roll: str) -> bool:
        try:
            records = self.get_student_score_summary(roll)
            total_awarded = sum(r.get("marks_awarded", 0) for r in records)
            total_max     = sum(r.get("max_marks", 0) for r in records)
            self.supabase.table("results").delete().eq("student_roll", roll).execute()
            self.supabase.table("results").insert({
                "id":           str(uuid.uuid4()),
                "student_roll": roll,
                "total_marks":  total_awarded,
                "max_total":    total_max,
                "status":       "faculty_reviewed",
                "finalized_at": datetime.now(timezone.utc).isoformat(),
            }).execute()
            return True
        except Exception as e:
            print(f"❌ Error finalizing result for {roll}: {e}")
            return False

    def save_result(self, roll, total, max_total):
        try:
            self.supabase.table("results").insert({
                "id":           str(uuid.uuid4()),
                "student_roll": roll,
                "total_marks":  total,
                "max_total":    max_total,
                "status":       "auto_graded",
                "finalized_at": datetime.now(timezone.utc).isoformat(),
            }).execute()
        except Exception as e:
            if "204" not in str(e):
                print(f"❌ Error saving final result: {e}")

    def save_raw_ocr_json(self, roll, raw_json):
        try:
            self.supabase.table("ocr_raw_outputs").insert({
                "id": str(uuid.uuid4()), "student_roll": roll, "raw_json": raw_json
            }).execute()
        except Exception as e:
            if "204" not in str(e):
                print(f"⚠️ Error saving raw OCR: {e}")

    # =========================================================
    # 6. PDF STORAGE
    # =========================================================

    def upload_answer_sheet(self, roll: str, pdf_bytes: bytes) -> str | None:
        file_path = f"{roll}.pdf"
        try:
            try:
                self.supabase.storage.from_("answer_sheets").remove([file_path])
            except Exception:
                pass
            self.supabase.storage.from_("answer_sheets").upload(
                path=file_path, file=pdf_bytes,
                file_options={"content-type": "application/pdf", "upsert": "true"},
            )
            return self.supabase.storage.from_("answer_sheets").get_public_url(file_path)
        except Exception as e:
            print(f"❌ Error uploading PDF for {roll}: {e}")
            return None

    def get_answer_sheet_url(self, roll: str) -> str | None:
        file_path = f"{roll}.pdf"
        try:
            return self.supabase.storage.from_("answer_sheets").get_public_url(file_path)
        except Exception as e:
            print(f"⚠️ Could not get PDF URL for {roll}: {e}")
            return None

    # =========================================================
    # 7. STUDENT NAME HELPER
    # =========================================================

    def get_student_name_from_answers(self, roll: str) -> str:
        try:
            res = self.supabase.table("student_answers")\
                .select("student_name").ilike("student_roll", roll)\
                .limit(1).maybe_single().execute()
            if res.data and res.data.get("student_name"):
                return res.data["student_name"]
        except Exception:
            pass
        try:
            res = self.supabase.table("users")\
                .select("full_name").ilike("identifier", roll)\
                .limit(1).maybe_single().execute()
            if res.data and res.data.get("full_name"):
                return res.data["full_name"]
        except Exception:
            pass
        return roll
