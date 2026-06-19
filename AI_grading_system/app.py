import streamlit as st
import os
import sys
import tempfile
import pandas as pd
from dotenv import load_dotenv
load_dotenv()


sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "database")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "OCR")))

from db_manager import DBManager
from ocr_new import CleanPDFSegmentationPipeline
from text_cleaner import TextCleaner
from grading_engine import GradingEngine
from clo_extractor import CLOExtractor
from rubric_generator import RubricGenerator

# --- CONFIGURATION ---
CONFIG = {
    "SUPABASE_URL": os.getenv("SUPABASE_URL"),
    "SUPABASE_KEY": os.getenv("SUPABASE_KEY"),
    "OCR_API_KEY": os.getenv("OCR_API_KEY"),
    "GEMINI_KEY": os.getenv("GEMINI_KEY"),
    "GROQ_KEY": os.getenv("GROQ_KEY")
}
# Initialize DB Manager
if 'db' not in st.session_state:
    try:
        st.session_state.db = DBManager(CONFIG["SUPABASE_URL"], CONFIG["SUPABASE_KEY"])
    except Exception as e:
        st.error(f"Failed to connect to Database: {e}")

# --- PAGE CONFIG ---
st.set_page_config(page_title="AI Grading System", layout="wide", page_icon="🎓")
st.title("🎓 AI Automated Grading System")


if "current_criteria" not in st.session_state:
    st.session_state.current_criteria = []
if "next_q_num" not in st.session_state:
    st.session_state.next_q_num = 1
if "active_paper_id" not in st.session_state:
    st.session_state.active_paper_id = None
if "active_paper_name" not in st.session_state:
    st.session_state.active_paper_name = None
if "active_course_id" not in st.session_state:
    st.session_state.active_course_id = None
if "active_course_name" not in st.session_state:
    st.session_state.active_course_name = None
if "selected_clo_id" not in st.session_state:
    st.session_state.selected_clo_id = None

tab1, tab2, tab3 = st.tabs(["🎓 Course & OBE Setup", "📝 Exam & Questions", "✅ Grade Papers"])


# =========================================================
# TAB 1: COURSE & OBE SETUP
# =========================================================
with tab1:
    st.header("🎓 Course & OBE Setup")
    st.info("💡 Create a course here and define its CLOs and PLOs. Once saved, you can assign CLOs to questions in the Exam & Questions tab.")

    # ── Section A: Create or load course ──────────────────
    st.subheader("1. Course")
    col_new, col_load = st.columns(2)

    with col_new:
        st.write("**Create New Course**")
        new_cname = st.text_input("Course Name", placeholder="e.g. Object Oriented Programming")
        new_ccode = st.text_input("Course Code", placeholder="e.g. CS-301")
        if st.button("➕ Create & Activate Course"):
            if new_cname and new_ccode:
                cid = st.session_state.db.create_course(new_cname, new_ccode)
                st.session_state.active_course_id   = cid
                st.session_state.active_course_name = f"{new_cname} ({new_ccode})"
                st.success(f"✅ Course created: {st.session_state.active_course_name}")
            else:
                st.error("Please enter both Course Name and Course Code.")

    with col_load:
        st.write("**Load Existing Course**")
        all_courses = st.session_state.db.get_all_courses()
        if all_courses:
            course_opts = {f"{c['course_name']} ({c['course_code']})": c['id'] for c in all_courses}
            chosen_label = st.selectbox("Select course", list(course_opts.keys()))
            if st.button("📂 Load & Activate"):
                st.session_state.active_course_id   = course_opts[chosen_label]
                st.session_state.active_course_name = chosen_label
                st.success(f"✅ Activated: {chosen_label}")
        else:
            st.info("No courses yet. Create one.")

    if st.session_state.active_course_name:
        st.info(f"📌 **Active Course:** {st.session_state.active_course_name}")
    else:
        st.warning("⚠️ No course activated. Create or load a course above to configure CLOs and PLOs.")

    if st.session_state.active_course_id:
        st.divider()

        # ── Section B: CLO/PLO Input ───────────────────────────
        st.subheader("2. CLO & PLO Configuration")

        input_method = st.radio(
            "How would you like to define CLOs and PLOs?",
            ["📄 Upload Course Document (PDF)", "✏️ Enter Manually"],
            horizontal=True
        )

        # ── Upload PDF ─────────────────────────────────────────
        if input_method == "📄 Upload Course Document (PDF)":
            st.caption("Upload your course outline or OBE specification document. The AI will extract CLOs, PLOs, and their mappings automatically.")
            uploaded_doc = st.file_uploader("Upload CLO/PLO Document", type=["pdf"], key="clo_pdf_upload")

            if uploaded_doc:
                if st.button("🤖 Extract CLOs & PLOs from Document"):
                    with st.spinner("Reading document and extracting OBE structure..."):
                        extractor = CLOExtractor()
                        result    = extractor.extract_from_pdf(uploaded_doc.read())

                    if result.get("error"):
                        st.error(f"❌ {result['error']}")
                    else:
                        st.session_state["_obe_extracted"] = result
                        st.success(f"✅ Extracted {len(result['clos'])} CLOs, {len(result['plos'])} PLOs, {len(result['clo_plo_mapping'])} mappings. Review below.")

                if "_obe_extracted" in st.session_state:
                    extracted = st.session_state["_obe_extracted"]
                    st.markdown("### Extracted CLOs (editable)")
                    edited_clos = []
                    for i, c in enumerate(extracted["clos"]):
                        with st.expander(f"CLO {c['clo_no']}", expanded=True):
                            cc1, cc2 = st.columns([4, 1])
                            with cc1:
                                desc = st.text_area("Description", value=c["description"], key=f"clo_desc_{i}")
                            with cc2:
                                lvl  = st.selectbox("Cognitive Level", ["C1","C2","C3","C4","C5","C6"],
                                                    index=["C1","C2","C3","C4","C5","C6"].index(c.get("cognitive_level","C1")),
                                                    key=f"clo_lvl_{i}")
                            edited_clos.append({"clo_no": c["clo_no"], "description": desc, "cognitive_level": lvl})

                    st.markdown("### Extracted PLOs (editable)")
                    edited_plos = []
                    for j, p in enumerate(extracted["plos"]):
                        with st.expander(f"PLO {p['plo_no']}", expanded=True):
                            pp1, pp2 = st.columns([4, 1])
                            with pp1:
                                pdesc = st.text_area("Description", value=p["description"], key=f"plo_desc_{j}")
                            with pp2:
                                pemp  = st.selectbox("Emphasis (1=High, 2=Med, 3=Low)",
                                                    [1, 2, 3],
                                                    index=int(p.get("level_of_emphasis", 1)) - 1,
                                                    key=f"plo_emp_{j}")
                            edited_plos.append({"plo_no": p["plo_no"], "description": pdesc, "level_of_emphasis": pemp})

                    if st.button("💾 Save CLOs, PLOs & Mappings to Database", type="primary"):
                        with st.spinner("Saving..."):
                            cid = st.session_state.active_course_id
                            st.session_state.db.delete_clos_by_course(cid)
                            st.session_state.db.delete_plos_by_course(cid)
                            clo_map = st.session_state.db.save_clos_batch(cid, edited_clos)
                            plo_map = st.session_state.db.save_plos_batch(cid, edited_plos)
                            st.session_state.db.save_clo_plo_mappings_batch(
                                clo_map, plo_map, extracted["clo_plo_mapping"]
                            )
                            del st.session_state["_obe_extracted"]
                        st.success("✅ OBE structure saved!")

        # ── Manual Entry ───────────────────────────────────────
        else:
            st.caption("Enter CLOs and PLOs manually. You can add mappings after saving.")

            st.markdown("#### CLOs")
            if "manual_clos" not in st.session_state:
                st.session_state.manual_clos = []

            with st.form("add_clo_form", clear_on_submit=True):
                mc1, mc2, mc3 = st.columns([1, 4, 1])
                with mc1:
                    clo_no_in  = st.number_input("CLO #", min_value=1, step=1)
                with mc2:
                    clo_desc_in= st.text_input("CLO Description")
                with mc3:
                    clo_lvl_in = st.selectbox("Level", ["C1","C2","C3","C4","C5","C6"])
                if st.form_submit_button("➕ Add CLO"):
                    if clo_desc_in:
                        st.session_state.manual_clos.append(
                            {"clo_no": int(clo_no_in), "description": clo_desc_in, "cognitive_level": clo_lvl_in}
                        )

            if st.session_state.manual_clos:
                st.dataframe(st.session_state.manual_clos, use_container_width=True)

            st.markdown("#### PLOs")
            if "manual_plos" not in st.session_state:
                st.session_state.manual_plos = []

            with st.form("add_plo_form", clear_on_submit=True):
                mp1, mp2, mp3 = st.columns([1, 4, 1])
                with mp1:
                    plo_no_in  = st.number_input("PLO #", min_value=1, step=1)
                with mp2:
                    plo_desc_in= st.text_input("PLO Description")
                with mp3:
                    plo_emp_in = st.selectbox("Emphasis", [1, 2, 3],
                                            format_func=lambda x: {1:"High",2:"Medium",3:"Low"}[x])
                if st.form_submit_button("➕ Add PLO"):
                    if plo_desc_in:
                        st.session_state.manual_plos.append(
                            {"plo_no": int(plo_no_in), "description": plo_desc_in, "level_of_emphasis": plo_emp_in}
                        )

            if st.session_state.manual_plos:
                st.dataframe(st.session_state.manual_plos, use_container_width=True)

            st.markdown("#### CLO → PLO Mappings")
            if "manual_mappings" not in st.session_state:
                st.session_state.manual_mappings = []

            with st.form("add_mapping_form", clear_on_submit=True):
                mm1, mm2 = st.columns(2)
                with mm1:
                    map_clo = st.number_input("CLO #", min_value=1, step=1, key="map_clo_in")
                with mm2:
                    map_plo = st.number_input("PLO #", min_value=1, step=1, key="map_plo_in")
                if st.form_submit_button("➕ Add Mapping"):
                    st.session_state.manual_mappings.append({"clo_no": int(map_clo), "plo_no": int(map_plo)})

            if st.session_state.manual_mappings:
                st.dataframe(st.session_state.manual_mappings, use_container_width=True)

            if st.button("💾 Save All to Database", type="primary"):
                if not st.session_state.manual_clos:
                    st.error("Add at least one CLO.")
                else:
                    with st.spinner("Saving..."):
                        cid = st.session_state.active_course_id
                        st.session_state.db.delete_clos_by_course(cid)
                        st.session_state.db.delete_plos_by_course(cid)
                        clo_map = st.session_state.db.save_clos_batch(cid, st.session_state.manual_clos)
                        plo_map = st.session_state.db.save_plos_batch(cid, st.session_state.manual_plos)
                        st.session_state.db.save_clo_plo_mappings_batch(
                            clo_map, plo_map, st.session_state.manual_mappings
                        )
                        st.session_state.manual_clos    = []
                        st.session_state.manual_plos    = []
                        st.session_state.manual_mappings= []
                    st.success("✅ OBE structure saved!")

        # Show current CLOs/PLOs in DB for this course
        st.divider()
        st.subheader("3. Current OBE Structure in Database")
        db_clos = st.session_state.db.get_clos_by_course(st.session_state.active_course_id)
        db_plos = st.session_state.db.get_plos_by_course(st.session_state.active_course_id)

        col_show1, col_show2 = st.columns(2)
        with col_show1:
            st.markdown("**CLOs**")
            if db_clos:
                st.dataframe(
                    [{"CLO": f"CLO{c['clo_no']}", "Level": c["cognitive_level"],
                    "Description": c["description"][:60]} for c in db_clos],
                    use_container_width=True, hide_index=True
                )
            else:
                st.info("No CLOs saved yet.")
        with col_show2:
            st.markdown("**PLOs**")
            if db_plos:
                emp_map = {1: "High", 2: "Medium", 3: "Low"}
                st.dataframe(
                    [{"PLO": f"PLO{p['plo_no']}",
                    "Emphasis": emp_map.get(p["level_of_emphasis"], "High"),
                    "Description": p["description"][:60]} for p in db_plos],
                    use_container_width=True, hide_index=True
                )
            else:
                st.info("No PLOs saved yet.")

# =========================================================
# TAB 2: DEFINE QUESTIONS & RUBRICS (unchanged)
# =========================================================
with tab2:

    st.header("Setup Exam Content")
    st.info("💡 To create a 2-question exam: Enter details for Q1, click Save, then enter details for Q2 and click Save again.")

    st.subheader("0. Select or Create Exam Paper")
    existing_papers = st.session_state.db.get_all_exam_papers()

    paper_col1, paper_col2 = st.columns(2)

    with paper_col1:
        st.write("**Create New Exam Paper**")
        new_course_name = st.text_input("Course Name", placeholder="e.g., Object Oriented Programming")
        new_course_code = st.text_input("Course Code (optional)", placeholder="e.g., CS-301")
        exam_type_new = st.selectbox("Exam Type", ["quiz", "assignment", "midterm", "final"],
                                      format_func=str.capitalize, key="new_paper_exam_type")
        if st.button("➕ Create & Activate Paper"):
            if new_course_name:
                pid = st.session_state.db.create_exam_paper(
                    new_course_name, new_course_code,
                    exam_type=exam_type_new,
                    course_id=st.session_state.active_course_id
                )
                st.session_state.active_paper_id = pid
                st.session_state.active_paper_name = f"{new_course_name} ({new_course_code})" if new_course_code else new_course_name
                st.session_state.next_q_num = 1
                st.session_state.current_criteria = []
                st.success(f"✅ Paper created and activated: **{st.session_state.active_paper_name}**")
            else:
                st.error("Please enter a course name.")

    with paper_col2:
        st.write("**Or Load Existing Paper**")
        if existing_papers:
            paper_options = {
                f"{p['course_name']} ({p['course_code']}) — {p['created_at'][:10]}": p['id']
                for p in existing_papers
            }
            selected_label = st.selectbox("Select existing paper", list(paper_options.keys()))
            if st.button("📂 Load & Activate Paper"):
                st.session_state.active_paper_id = paper_options[selected_label]
                st.session_state.active_paper_name = selected_label
                st.success(f"✅ Activated: **{selected_label}**")
        else:
            st.info("No existing papers found. Create one first.")

    if st.session_state.active_paper_name:
        st.info(f"📌 **Active Paper:** {st.session_state.active_paper_name}")
    else:
        st.warning("⚠️ No exam paper activated. Please create or load one before saving questions.")

    st.divider()

    with st.container():
        col_q1, col_q2 = st.columns([1, 2])

        with col_q1:
            st.subheader("1. Question Details")
            q_no = st.number_input("Question Number", min_value=1, step=1, key="q_input", value=st.session_state.next_q_num)
            max_marks = st.number_input("Total Marks", min_value=1.0, step=0.5, value=10.0)
            q_text = st.text_area("Question Text", height=150, placeholder="Enter the full question here...")
            model_ans = st.text_area("Model Answer (Optional)", height=150, placeholder="Enter the ideal answer...")
            # CLO Assignment (OBE)
            st.markdown("**CLO Assignment** *(Optional)*")
            course_clos = []
            if st.session_state.active_course_id:
                course_clos = st.session_state.db.get_clos_by_course(st.session_state.active_course_id)

            if course_clos:
                clo_opts = {"— None (no CLO) —": None}
                for cl in course_clos:
                    clo_opts[f"CLO{cl['clo_no']} ({cl['cognitive_level']}): {cl['description'][:55]}"] = cl["id"]
                chosen_clo_label = st.selectbox("Assign CLO to this question", list(clo_opts.keys()))
                st.session_state.selected_clo_id = clo_opts[chosen_clo_label]
                if st.session_state.selected_clo_id:
                    sel_clo = next((c for c in course_clos if c["id"] == st.session_state.selected_clo_id), None)
                    if sel_clo:
                        bloom_names = {"C1":"Remembering","C2":"Understanding","C3":"Applying",
                                       "C4":"Analyzing","C5":"Evaluating","C6":"Creating"}
                        st.caption(f"📚 {sel_clo['cognitive_level']} — {bloom_names.get(sel_clo['cognitive_level'],'')} | {sel_clo['description']}")
            else:
                st.caption("Set up CLOs in Tab 1 to enable CLO assignment.")
                st.session_state.selected_clo_id = None


            # Sub-part toggle
            is_subpart = st.checkbox("This is a sub-part of another question")
            parent_q_id = None
            part_label = None

            if is_subpart:
                part_label = st.text_input(
                    "Part Label",
                    placeholder="e.g. a, b, c or i, ii, iii",
                    help="Enter the sub-part label exactly as it appears on the exam"
                )
                # Load parent questions from active paper
                if st.session_state.active_paper_id:
                    parent_qs = st.session_state.db.get_parent_questions_by_paper(
                        st.session_state.active_paper_id
                    )
                    if parent_qs:
                        parent_options = {
                            f"Q{p['question_no']}: {p['question_text'][:60]}...": p['id']
                            for p in parent_qs
                        }
                        selected_parent = st.selectbox(
                            "Select Parent Question", list(parent_options.keys())
                        )
                        parent_q_id = parent_options[selected_parent]

                        # Show remaining marks for this parent
                        parent_data = st.session_state.db.get_question_by_id(parent_q_id)
                        existing_subs = st.session_state.db.get_subparts_by_parent(parent_q_id)
                        if parent_data:
                            used = sum(float(s.get('max_marks', 0)) for s in existing_subs)
                            remaining = float(parent_data['max_marks']) - used
                            if remaining > 0:
                                st.info(f"📊 Parent Q{parent_data['question_no']} — Total: {parent_data['max_marks']} marks | Already assigned: {used} | Remaining: {remaining}")
                            else:
                                st.warning(f"⚠️ All {parent_data['max_marks']} marks already assigned to sub-parts of Q{parent_data['question_no']}.")
                    else:
                        st.warning("No parent questions found. Save the parent question first.")
                else:
                    st.warning("Activate an exam paper first.")
        with col_q2:
            st.subheader("2. Rubric Builder")
            st.caption(f"Define marking criteria for Question {q_no}")

            # AI Rubric Generation
            if st.session_state.selected_clo_id and q_text:
                if st.button("🤖 Generate Rubric with AI"):
                    with st.spinner("Generating rubric criteria based on CLO and cognitive level..."):
                        clo_info = st.session_state.db.get_clo_by_id(st.session_state.selected_clo_id)
                        if clo_info:
                            generator = RubricGenerator()
                            generated = generator.generate(
                                question_text   = q_text,
                                clo_description = clo_info["description"],
                                cognitive_level = clo_info["cognitive_level"],
                                max_marks       = max_marks,
                                model_answer    = model_ans
                            )
                            st.session_state.current_criteria = generated
                            st.success(f"✅ Generated {len(generated)} criteria. Review below, edit if needed, then save.")
                            st.rerun()
            elif not q_text:
                st.caption("Enter question text above to enable AI rubric generation.")
            else:
                st.caption("Assign a CLO in the question details to enable AI rubric generation.")
            st.markdown("---")

            with st.form("rubric_form", clear_on_submit=True):
                c_name = st.text_input("Criterion Name (e.g., 'Correct Syntax')")
                c_marks = st.number_input("Marks", min_value=0.5, step=0.5, format="%.1f")
                c_desc = st.text_input("Details/Description (e.g., 'Must use correct for-loop syntax')")
                c_required = st.checkbox("Is this criterion REQUIRED?", value=True)

                add_crit = st.form_submit_button("➕ Add Criterion")

                if add_crit:
                    if c_name and c_desc:
                        st.session_state.current_criteria.append({
                            "criterion": c_name,
                            "max_marks": float(c_marks),
                            "details": c_desc,
                            "required": c_required
                        })
                        st.success(f"Added: {c_name}")
                    else:
                        st.error("Please provide both Name and Details.")

            if st.session_state.current_criteria:
                st.write("### 📋 Current Criteria List")

                to_delete = None
                for idx, crit in enumerate(st.session_state.current_criteria):
                    with st.container(border=True):
                        row1, row2, row3 = st.columns([3, 1, 1])

                        with row1:
                            new_name = st.text_input(
                                "Criterion Name",
                                value=crit["criterion"],
                                key=f"crit_name_{idx}",
                                label_visibility="collapsed"
                            )
                            new_desc = st.text_input(
                                "Details",
                                value=crit["details"],
                                key=f"crit_desc_{idx}",
                                label_visibility="collapsed"
                            )
                        with row2:
                            new_marks = st.number_input(
                                "Marks",
                                min_value=0.5,
                                max_value=float(max_marks),
                                value=float(crit["max_marks"]),
                                step=0.5,
                                key=f"crit_marks_{idx}",
                                label_visibility="collapsed"
                            )
                            new_req = st.checkbox(
                                "Required",
                                value=crit.get("required", True),
                                key=f"crit_req_{idx}"
                            )
                        with row3:
                            st.write("")
                            if st.button("🗑️ Delete", key=f"del_crit_{idx}"):
                                to_delete = idx

                        # Apply edits live back to session state
                        st.session_state.current_criteria[idx]["criterion"] = new_name
                        st.session_state.current_criteria[idx]["details"]   = new_desc
                        st.session_state.current_criteria[idx]["max_marks"] = new_marks
                        st.session_state.current_criteria[idx]["required"]  = new_req

                # Handle deletion outside the loop to avoid index errors
                if to_delete is not None:
                    st.session_state.current_criteria.pop(to_delete)
                    st.rerun()

                current_total = sum(c['max_marks'] for c in st.session_state.current_criteria)
                if current_total != max_marks:
                    st.warning(f"⚠️ Mark Mismatch: Rubric Total ({current_total}) != Question Total ({max_marks})")
                else:
                    st.success("✅ Marks Match!")

    st.divider()

    if st.button("💾 Save Question & Rubric to Database", type="primary"):
        if not q_text:
            st.error("❌ Error: Question text is missing.")
        elif not st.session_state.current_criteria:
            st.error("❌ Error: No rubric criteria added.")
        else:
            with st.spinner("Saving to Database..."):
                try:
                    if not st.session_state.active_paper_id:
                        st.error("❌ No exam paper activated. Please create or load a paper first.")
                        st.stop()

                    # Validate sub-part marks don't exceed parent total
                    if is_subpart and parent_q_id:
                        parent_q = st.session_state.db.get_question_by_id(parent_q_id)
                        if parent_q:
                            existing_subparts = st.session_state.db.get_subparts_by_parent(parent_q_id)
                            already_assigned = sum(float(sp.get('max_marks', 0)) for sp in existing_subparts)
                            if already_assigned + max_marks > float(parent_q['max_marks']):
                                remaining = float(parent_q['max_marks']) - already_assigned
                                st.error(
                                    f"❌ Marks exceeded! Parent Q{parent_q['question_no']} has "
                                    f"{parent_q['max_marks']} total marks. Already assigned: "
                                    f"{already_assigned}. Remaining: {remaining}. "
                                    f"You tried to assign: {max_marks}."
                                )
                                st.stop()

                    q_id = st.session_state.db.save_question(
                        question_no=q_no,
                        question_text=q_text,
                        max_marks=max_marks,
                        paper_id=st.session_state.active_paper_id,
                        parent_question_id=parent_q_id if is_subpart else None,
                        part_label=part_label if is_subpart else None,
                        is_subpart=is_subpart,
                        clo_id=st.session_state.selected_clo_id
                    )

                    if q_id:
                        if model_ans:
                            st.session_state.db.save_model_answer(q_id, q_no, model_ans)
                        st.session_state.db.save_rubric_criteria(q_id, st.session_state.current_criteria)
                        st.success(f"✅ Question {q_no} Saved Successfully!")
                        st.session_state.current_criteria = []
                        st.session_state.next_q_num = q_no + 1
                        st.rerun()
                except Exception as e:
                    st.error(f"❌ Save failed: {e}")


# =========================================================
# TAB 3: GRADE PAPERS
# =========================================================
with tab3:
    # Session state initialization
    if "batch_results" not in st.session_state:
        # batch_results is a list of dicts:
        # { roll, name, file, error, graded_questions }
        # graded_questions: list of {grade_id, question_no, marks_awarded, max_marks, llm_feedback, faculty_feedback}
        st.session_state.batch_results = []

    if "edit_state" not in st.session_state:
        # edit_state: { roll: { question_no: {marks, faculty_feedback} } }
        st.session_state.edit_state = {}

    all_papers = st.session_state.db.get_all_exam_papers()
    if not all_papers:
        st.warning("⚠️ No exam papers found. Please define questions in Tab 1 first.")
        st.stop()

    paper_choices = {
        f"{p['course_name']} ({p['course_code']}) — {p['created_at'][:10]}": p['id']
        for p in all_papers
    }
    selected_paper_label = st.selectbox("📚 Select Exam Paper to Grade Against", list(paper_choices.keys()))
    selected_paper_id = paper_choices[selected_paper_label]

    uploaded_files = st.file_uploader(
        "Upload Student Exam PDFs (Batch)",
        type=["pdf"],
        accept_multiple_files=True
    )

    # -------------------------------------------------------
    # GRADING PIPELINE
    # -------------------------------------------------------
    if uploaded_files and st.button("🚀 Start Batch Grading Pipeline", type="primary"):
        st.session_state.batch_results = []
        st.session_state.edit_state = {}

        total_files = len(uploaded_files)
        overall_bar = st.progress(0)
        st.write(f"Processing **{total_files}** student(s)...")

        for file_index, uploaded_file in enumerate(uploaded_files):
            st.markdown(f"---\n**📄 Processing: `{uploaded_file.name}` ({file_index+1}/{total_files})**")
            status = st.empty()
            bar = st.progress(0)

            try:
                # --- PHASE 1: OCR + PDF UPLOAD ---
                status.text("Phase 1: Scanning PDF & uploading to storage...")
                bar.progress(10)

                pdf_bytes = uploaded_file.getvalue()

                with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                    tmp.write(pdf_bytes)
                    tmp_path = tmp.name

                ocr = CleanPDFSegmentationPipeline(CONFIG["OCR_API_KEY"])
                result = ocr.process_pdf(tmp_path)

                roll = result["student_info"].get("roll_number", "").strip()
                student_name = result["student_info"].get("name", roll) or roll

                if not roll:
                    st.error(f"❌ `{uploaded_file.name}`: Could not find Roll Number. Skipping.")
                    st.session_state.batch_results.append({
                        "roll": "Unknown", "name": "Unknown",
                        "file": uploaded_file.name,
                        "error": "No roll number found",
                        "graded_questions": []
                    })
                    os.remove(tmp_path)
                    overall_bar.progress((file_index + 1) / total_files)
                    continue

                # Upload PDF to Supabase Storage bucket 'answer_sheets'
                status.text(f"Student: {roll} — Uploading answer sheet to storage...")
                pdf_url = st.session_state.db.upload_answer_sheet(roll=roll, pdf_bytes=pdf_bytes)
                if pdf_url:
                    status.text(f"✅ PDF stored for {roll}")
                else:
                    st.warning(f"⚠️ PDF upload failed for {roll}. Grading will continue without it.")

                bar.progress(25)
                os.remove(tmp_path)

                # --- PHASE 2: CLEANING & SAVING ANSWERS ---
                status.text("Phase 2: Cleaning & saving answers...")
                cleaner = TextCleaner(subject_domain="General")
                q_map = st.session_state.db.get_question_id_map()

                for ans in result['answers']:
                    qno = str(ans["question_no"])
                    raw = ans["raw_text"]
                    cleaned = cleaner.clean_text(raw, f"Q{qno}")
                    q_id = q_map.get(qno)
                    st.session_state.db.save_student_answer(
                        roll=roll,
                        qno=qno,
                        raw_text=raw,
                        cleaned_text=cleaned,
                        question_id=q_id
                    )

                bar.progress(50)

                # --- PHASE 3: AI GRADING (save to DB) ---
                status.text("Phase 3: AI Grading...")
                grader = GradingEngine(CONFIG["GROQ_KEY"])
                questions = st.session_state.db.get_questions_by_paper(selected_paper_id)
                questions.sort(key=lambda x: (int(x['question_no']), x.get('part_label') or ''))

                # Build answer map using answer_key (e.g. "1", "2a", "2b")
                student_answers_list = st.session_state.db.get_student_answers_by_roll(roll)
                student_answers_map = {
                    str(item["question_no"]): item["cleaned_text"]
                    for item in student_answers_list
                }

                # Group questions by parent for sibling context
                from collections import defaultdict
                parent_groups = defaultdict(list)
                for q in questions:
                    parent_id = q.get('parent_question_id') or q['id']
                    parent_groups[parent_id].append(q)

                for q in questions:
                    q_no = str(q['question_no'])
                    q_id = q['id']
                    part_label = q.get('part_label')

                    # Build the answer key to look up student answer
                    answer_key = f"{q_no}{part_label}" if part_label else q_no
                    student_text = student_answers_map.get(answer_key) or student_answers_map.get(q_no)

                    # Build sibling context for dependent sub-parts
                    sibling_context = None
                    if part_label and q.get('parent_question_id'):
                        siblings = parent_groups.get(q['parent_question_id'], [])
                        context_parts = []
                        for sib in siblings:
                            sib_label = sib.get('part_label', '')
                            sib_key = f"{sib['question_no']}{sib_label}" if sib_label else str(sib['question_no'])
                            sib_answer = student_answers_map.get(sib_key, '')
                            if sib_answer and sib_label != part_label:
                                context_parts.append(f"Part {sib_label}: {sib_answer[:300]}")
                        if context_parts:
                            sibling_context = "\n".join(context_parts)

                    display_label = f"Q{q_no}{part_label}" if part_label else f"Q{q_no}"
                    status.text(f"Grading {display_label} for {roll}...")

                    if student_text:
                        try:
                            rubric = st.session_state.db.get_rubric(q_id)
                            # Fetch CLO info if question has one
                            clo_desc_g, cog_level_g = None, None
                            if q.get("clo_id"):
                                clo_info_g = st.session_state.db.get_clo_by_id(q["clo_id"])
                                if clo_info_g:
                                    clo_desc_g  = clo_info_g.get("description")
                                    cog_level_g = clo_info_g.get("cognitive_level")
                            res = grader.grade_answer(
                                question_text=q['question_text'],
                                model_answer=q.get('model_answer', ''),
                                student_answer=student_text,
                                rubric=rubric,
                                max_marks=q['max_marks'],
                                clo_description=clo_desc_g,
                                cognitive_level=cog_level_g
                            )
                            st.session_state.db.save_grade(
                                student_roll=roll,
                                question_no=q_no,
                                marks_awarded=res['total_marks'],
                                max_marks=q['max_marks'],
                                feedback=res['feedback'],
                                auto_graded=True,
                                question_id=q_id
                            )
                        except Exception as e:
                            st.warning(f"⚠️ Error grading {display_label} for {roll}: {e}")
                            st.session_state.db.save_grade(
                                student_roll=roll, question_no=q_no,
                                marks_awarded=0.0, max_marks=q['max_marks'],
                                feedback=f"Grading error: {str(e)}",
                                auto_graded=True, question_id=q_id
                            )
                    else:
                        st.session_state.db.save_grade(
                        student_roll=roll, question_no=q_no,
                        marks_awarded=0.0, max_marks=q['max_marks'],
                        feedback="Not Attempted / Answer not found in scan.",
                        auto_graded=True, question_id=q_id
                    )

                bar.progress(90)

                # --- PHASE 4: LOAD GRADES FOR REVIEW UI ---
                status.text("Loading grades for review...")
                graded_questions = st.session_state.db.get_full_grade_details(roll)

                # Initialize edit state for this student
                st.session_state.edit_state[roll] = {
                    str(gq["question_no"]): {
                        "marks": gq.get("marks_awarded", 0),
                        "faculty_feedback": gq.get("faculty_feedback", "") or ""
                    }
                    for gq in graded_questions
                }

                bar.progress(100)
                status.success(f"✅ Done: {roll}")

                st.session_state.batch_results.append({
                    "roll": roll,
                    "name": student_name,
                    "file": uploaded_file.name,
                    "error": None,
                    "graded_questions": graded_questions
                })

            except Exception as e:
                st.error(f"❌ Pipeline failed for `{uploaded_file.name}`: {e}")
                st.session_state.batch_results.append({
                    "roll": "Unknown", "name": "Unknown",
                    "file": uploaded_file.name,
                    "error": str(e),
                    "graded_questions": []
                })

            overall_bar.progress((file_index + 1) / total_files)

        st.success(f"🎉 Batch Complete! Review results below, edit marks if needed, then Submit.")

    # -------------------------------------------------------
    # REVIEW UI — Student Cards + Edit Modal
    # -------------------------------------------------------
    if st.session_state.batch_results:
        st.divider()
        st.subheader("📋 Batch Results — Review & Edit Before Submitting")
        st.caption("Click the ✏️ pencil icon on any student card to review LLM feedback, edit marks, and add faculty notes.")

        # SUBMIT ALL RESULTS BUTTON (top-level)
        col_submit, col_spacer = st.columns([1, 3])
        with col_submit:
            if st.button("✅ Submit All Results to Database", type="primary", key="submit_all_top"):
                with st.spinner("Saving all edits and finalizing results..."):
                    all_ok = True
                    for student in st.session_state.batch_results:
                        roll = student["roll"]
                        if student["error"] or roll == "Unknown":
                            continue
                        # Save all edits from edit_state
                        for gq in student["graded_questions"]:
                            q_no = str(gq["question_no"])
                            grade_id = gq["id"]
                            edited = st.session_state.edit_state.get(roll, {}).get(q_no, {})
                            ok = st.session_state.db.update_grade(
                                grade_id=grade_id,
                                marks_awarded=edited.get("marks", gq.get("marks_awarded", 0)),
                                faculty_feedback=edited.get("faculty_feedback", "")
                            )
                            if not ok:
                                all_ok = False
                        # Finalize in results table
                        st.session_state.db.finalize_student_result(roll)

                if all_ok:
                    st.success("🎉 All results submitted and saved to database!")
                else:
                    st.warning("⚠️ Some updates may have failed. Please check the logs.")

        st.divider()

        # --- STUDENT CARDS ---
        for student in st.session_state.batch_results:
            roll = student["roll"]
            name = student.get("name", roll)

            if student["error"]:
                with st.container(border=True):
                    st.error(f"❌ **{roll}** — `{student['file']}` — Failed: {student['error']}")
                continue

            graded_qs = student["graded_questions"]
            total_awarded = sum(gq.get("marks_awarded", 0) for gq in graded_qs)
            total_max = sum(gq.get("max_marks", 0) for gq in graded_qs)

            # Read edited totals from edit_state (live totals)
            edited_total = sum(
                st.session_state.edit_state.get(roll, {}).get(str(gq["question_no"]), {}).get("marks", gq.get("marks_awarded", 0))
                for gq in graded_qs
            )

            with st.container(border=True):
                card_col1, card_col2, card_col3, card_col4, card_col5 = st.columns([3, 2, 2, 2, 1])

                with card_col1:
                    st.markdown(f"**{name}**")
                    st.caption(roll)
                with card_col2:
                    st.metric("AI Score", f"{total_awarded:.1f} / {total_max}")
                with card_col3:
                    st.metric("Edited Score", f"{edited_total:.1f} / {total_max}")
                with card_col4:
                    pct = (edited_total / total_max * 100) if total_max > 0 else 0
                    st.metric("Percentage", f"{pct:.1f}%")
                with card_col5:
                    edit_key = f"show_edit_{roll}"
                    if edit_key not in st.session_state:
                        st.session_state[edit_key] = False
                    if st.button("✏️", key=f"pencil_{roll}", help="Edit marks & view feedback"):
                        st.session_state[edit_key] = not st.session_state[edit_key]

                # --- EDIT PANEL (inline below card) ---
                if st.session_state.get(f"show_edit_{roll}", False):
                    st.divider()

                    # View Answer Sheet button
                    pdf_url = st.session_state.db.get_answer_sheet_url(roll)
                    if pdf_url:
                        st.markdown(
                            f'<a href="{pdf_url}" target="_blank">'
                            f'<button style="background:#0066cc;color:white;border:none;padding:8px 16px;border-radius:6px;cursor:pointer;">'
                            f'📄 View Answer Sheet PDF</button></a>',
                            unsafe_allow_html=True
                        )
                    else:
                        st.caption("📄 Answer sheet PDF not available in storage.")

                    st.markdown(f"#### ✏️ Editing: {name} ({roll})")

                    # Per-question editing
                    for gq in sorted(graded_qs, key=lambda x: int(x["question_no"]) if str(x["question_no"]).isdigit() else x["question_no"]):
                        q_no = str(gq["question_no"])
                        max_m = gq.get("max_marks", 0)
                        llm_feedback = gq.get("feedback", "No feedback available.")
                        grade_id = gq["id"]

                        # Initialize edit state if missing
                        if roll not in st.session_state.edit_state:
                            st.session_state.edit_state[roll] = {}
                        if q_no not in st.session_state.edit_state[roll]:
                            st.session_state.edit_state[roll][q_no] = {
                                "marks": gq.get("marks_awarded", 0),
                                "faculty_feedback": gq.get("faculty_feedback", "") or ""
                            }

                        # Expandable per-question section
                        with st.expander(
                            f"Q{q_no} — Score: {st.session_state.edit_state[roll][q_no]['marks']:.1f} / {max_m}",
                            expanded=False
                        ):
                            qcol1, qcol2 = st.columns([1, 2])

                            with qcol1:
                                st.markdown("**Marks (Editable)**")
                                new_marks = st.number_input(
                                    f"Marks for Q{q_no}",
                                    min_value=0.0,
                                    max_value=float(max_m),
                                    value=float(st.session_state.edit_state[roll][q_no]["marks"]),
                                    step=0.5,
                                    key=f"marks_{roll}_{q_no}",
                                    label_visibility="collapsed"
                                )
                                st.caption(f"Max: {max_m}")
                                # Update edit state live
                                st.session_state.edit_state[roll][q_no]["marks"] = new_marks

                            with qcol2:
                                st.markdown("**🤖 LLM Feedback**")
                                st.info(llm_feedback if llm_feedback else "No LLM feedback recorded.")

                            st.markdown("**💬 Faculty Feedback (Optional)**")
                            fac_feedback = st.text_area(
                                f"Faculty feedback for Q{q_no}",
                                value=st.session_state.edit_state[roll][q_no]["faculty_feedback"],
                                key=f"fac_feedback_{roll}_{q_no}",
                                placeholder="Add your own comments here (optional)...",
                                height=80,
                                label_visibility="collapsed"
                            )
                            # Update edit state live
                            st.session_state.edit_state[roll][q_no]["faculty_feedback"] = fac_feedback

                    st.divider()

                    # Save edits for this student only
                    save_col, cancel_col = st.columns([1, 1])
                    with save_col:
                        if st.button(f"💾 Save Changes for {roll}", key=f"save_{roll}"):
                            with st.spinner("Saving..."):
                                success = True
                                for gq in graded_qs:
                                    q_no = str(gq["question_no"])
                                    grade_id = gq["id"]
                                    edited = st.session_state.edit_state.get(roll, {}).get(q_no, {})
                                    ok = st.session_state.db.update_grade(
                                        grade_id=grade_id,
                                        marks_awarded=edited.get("marks", gq.get("marks_awarded", 0)),
                                        faculty_feedback=edited.get("faculty_feedback", "")
                                    )
                                    if not ok:
                                        success = False
                            if success:
                                st.success(f"✅ Changes saved for {roll}!")
                            else:
                                st.error("⚠️ Some saves failed. Please retry.")

                    with cancel_col:
                        if st.button(f"✖️ Close", key=f"close_{roll}"):
                            st.session_state[f"show_edit_{roll}"] = False
                            st.rerun()
                    # CLO / PLO Attainment
                attainment = st.session_state.db.get_clo_attainment(roll, selected_paper_id)
                if attainment["clo_attainment"]:
                    with st.expander(f"📊 CLO & PLO Attainment — {roll}"):
                        st.markdown("**CLO Attainment**")
                        for clo in attainment["clo_attainment"]:
                            pct  = clo["attainment_pct"]
                            icon = "🟢" if pct >= 50 else "🔴"
                            st.write(f"{icon} CLO{clo['clo_no']} ({clo['cognitive_level']}): "
                                     f"{clo['description'][:55]}... → **{pct}%** "
                                     f"({clo['awarded_marks']}/{clo['total_marks']} marks)")
                        st.markdown("**PLO Attainment**")
                        for plo in attainment["plo_attainment"]:
                            pct    = plo["attainment_pct"]
                            status = "✅ PASS" if plo["passed"] else "❌ FAIL"
                            emp    = plo["emphasis_label"]
                            st.write(f"{status} PLO{plo['plo_no']} [{emp} emphasis]: "
                                     f"**{pct}%** — {plo['description'][:55]}...")
                            
        # SUBMIT ALL RESULTS BUTTON (bottom, repeated for convenience)
        st.divider()
        if st.button("✅ Submit All Results to Database", type="primary", key="submit_all_bottom"):
            with st.spinner("Saving all edits and finalizing results..."):
                all_ok = True
                for student in st.session_state.batch_results:
                    roll = student["roll"]
                    if student["error"] or roll == "Unknown":
                        continue
                    for gq in student["graded_questions"]:
                        q_no = str(gq["question_no"])
                        grade_id = gq["id"]
                        edited = st.session_state.edit_state.get(roll, {}).get(q_no, {})
                        ok = st.session_state.db.update_grade(
                            grade_id=grade_id,
                            marks_awarded=edited.get("marks", gq.get("marks_awarded", 0)),
                            faculty_feedback=edited.get("faculty_feedback", "")
                        )
                        if not ok:
                            all_ok = False
                    st.session_state.db.finalize_student_result(roll)
            if all_ok:
                st.success("🎉 All results submitted and saved to database!")
            else:
                st.warning("⚠️ Some updates may have failed. Please check the logs.")
               