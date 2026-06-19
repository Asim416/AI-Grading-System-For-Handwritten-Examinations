"""
grading_engine.py
=================
AI grading engine using Groq / Llama-3.3-70b.
Now supports OBE context: CLO description + Bloom's cognitive level are
injected into the grading prompt when available, improving alignment
with institutional learning outcomes.
"""

import json
import re
from groq import Groq

# Bloom's taxonomy descriptions injected into the prompt when a CLO is present
BLOOM_CONTEXT = {
    "C1": "Remembering — student should recall facts, definitions, or basic concepts accurately.",
    "C2": "Understanding — student should explain concepts in their own words, not just quote definitions.",
    "C3": "Applying — student should use the concept to solve a problem or demonstrate a practical scenario.",
    "C4": "Analyzing — student should break down information, compare components, and draw connections.",
    "C5": "Evaluating — student should justify a decision or critique a position with evidence and reasoning.",
    "C6": "Creating — student should produce something new that synthesises knowledge in an original way.",
}


class GradingEngine:
    def __init__(self, api_key: str):
        from llm_config import get_llm_client
        self.client, self.model = get_llm_client()

    def grade_answer(
        self,
        question_text:   str,
        model_answer:    str,
        student_answer:  str,
        rubric:          list,
        max_marks:       float,
        sibling_context: str  = None,
        clo_description: str  = None,
        cognitive_level: str  = None,
    ) -> dict:
        """
        Grades a student answer.

        OBE parameters (all optional – backward compatible):
          clo_description  – CLO description text from the course document.
          cognitive_level  – Bloom's level: C1, C2, C3, C4, C5, or C6.
        """

        # ── Build rubric string ──────────────────────────────────────────────
        rubric_str = ""
        if rubric:
            rubric_str = "Rubric Criteria:\n"
            for item in rubric:
                crit = item.get("criterion", "") if isinstance(item, dict) else ""
                det  = item.get("details",   "") if isinstance(item, dict) else ""
                m    = item.get("max_marks_of_criterion",
                                item.get("max_marks", 0)) if isinstance(item, dict) else 0
                rubric_str += f"  - {crit}: {det} (Max: {m} marks)\n"

        # ── Build OBE context block ──────────────────────────────────────────
        obe_block = ""
        if clo_description or cognitive_level:
            obe_block = "\nOBE CONTEXT:\n"
            if clo_description:
                obe_block += f"  Course Learning Outcome (CLO): {clo_description}\n"
            if cognitive_level:
                bloom_desc = BLOOM_CONTEXT.get(cognitive_level.upper(), "")
                obe_block += f"  Cognitive Level: {cognitive_level.upper()} — {bloom_desc}\n"
            obe_block += (
                "  Grade the answer with this learning outcome and cognitive level in mind.\n"
                "  Do NOT penalise the student for not reaching a higher cognitive level than required.\n"
            )

        # ── Build sibling context block ──────────────────────────────────────
        sibling_block = ""
        if sibling_context:
            sibling_block = (
                f"\nCONTEXT FROM RELATED SUB-PARTS "
                f"(reference only — do not re-grade these):\n{sibling_context}\n"
            )

        # ── Full prompt ──────────────────────────────────────────────────────
        prompt = f"""
You are a strict academic grader. Grade objectively and consistently.

QUESTION: {question_text}
TOTAL MARKS AVAILABLE: {max_marks}

MODEL ANSWER: {model_answer}

STUDENT ANSWER: {student_answer}
{sibling_block}{obe_block}
{rubric_str}

GRADING RULES:
- Award marks ONLY based on the rubric criteria above.
- Do NOT award marks for content not in the rubric.
- If the student's answer matches the model answer concept, award full criterion marks.
- If it partially matches, award proportional marks.
- If it is wrong or missing, award 0 for that criterion.
- Total marks MUST NOT exceed {max_marks}.
- Total marks MUST equal the sum of all individual criterion marks.

Respond in this EXACT JSON format only — no markdown, no explanation:
{{
    "total_marks": <sum of all criterion marks as float>,
    "feedback": "<2-3 sentences: what the student did correctly and what was missing>"
}}
"""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
            )

            raw_text = (response.choices[0].message.content or "").strip()

            if raw_text.startswith("```"):
                raw_text = re.sub(
                    r"^```json|^```|```$", "", raw_text, flags=re.MULTILINE
                ).strip()

            result   = json.loads(raw_text)
            awarded  = float(result.get("total_marks", 0))
            if awarded > float(max_marks):
                awarded = float(max_marks)

            return {
                "total_marks": awarded,
                "feedback":    result.get("feedback", "Graded by AI."),
            }

        except Exception as e:
            print(f"❌ Grading Error: {e}")
            return {
                "total_marks": 0.0,
                "feedback":    "Error during AI grading. Please review manually.",
            }
