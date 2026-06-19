"""
rubric_generator.py
===================
Auto-generates marking rubric criteria using an LLM.

The LLM receives:
  - Question text
  - CLO description
  - Bloom's cognitive level (C1-C6) with its full meaning
  - Max marks

It returns a list of criteria the teacher can review and edit before saving.
"""

import json
import re
from groq import Groq

# (kept for reference only — actual client now comes from llm_config.py)

# ── Bloom's Taxonomy reference ────────────────────────────────────────────────
BLOOM_TAXONOMY = {
    "C1": {
        "name":        "Remembering",
        "description": "Recall facts, definitions, terminology and basic concepts from memory.",
        "verbs":       "define, list, name, recall, recognize, state, identify, reproduce",
        "expectation": "Student must accurately recall and state specific facts, definitions or concepts.",
        "guidance":    "Award marks for factual accuracy. Partial credit for partially-correct recalls."
    },
    "C2": {
        "name":        "Understanding",
        "description": "Explain ideas or concepts in own words; interpret, classify, summarize.",
        "verbs":       "explain, describe, interpret, summarize, classify, compare, discuss, paraphrase",
        "expectation": "Student must demonstrate comprehension by explaining concepts in their own words.",
        "guidance":    "Award marks for clarity of explanation and correctness of interpretation."
    },
    "C3": {
        "name":        "Applying",
        "description": "Use knowledge in new situations; solve problems; implement procedures.",
        "verbs":       "apply, calculate, demonstrate, implement, solve, use, execute, show",
        "expectation": "Student must apply concepts to solve a problem or demonstrate in a practical scenario.",
        "guidance":    "Award marks for correct method/procedure and correct final answer."
    },
    "C4": {
        "name":        "Analyzing",
        "description": "Break down information; find patterns; draw connections; differentiate components.",
        "verbs":       "analyze, compare, differentiate, examine, break down, organize, attribute, contrast",
        "expectation": "Student must analyze components, find relationships and draw meaningful conclusions.",
        "guidance":    "Award marks for depth of analysis and correctness of connections drawn."
    },
    "C5": {
        "name":        "Evaluating",
        "description": "Make judgments based on criteria; justify decisions; critique and assess.",
        "verbs":       "evaluate, justify, critique, assess, argue, defend, judge, rank, appraise",
        "expectation": "Student must evaluate options and justify their reasoning with evidence.",
        "guidance":    "Award marks for quality of reasoning, use of evidence and soundness of judgment."
    },
    "C6": {
        "name":        "Creating",
        "description": "Produce new work by combining elements in a novel way; design; construct.",
        "verbs":       "design, create, construct, formulate, develop, plan, produce, invent",
        "expectation": "Student must create or design something new demonstrating synthesis of knowledge.",
        "guidance":    "Award marks for originality, completeness and correctness of the created artefact."
    },
}


class RubricGenerator:
    def __init__(self, api_key: str = None):
        from llm_config import get_llm_client
        self.client, self.model = get_llm_client()

    def generate(
        self,
        question_text:    str,
        clo_description:  str,
        cognitive_level:  str,
        max_marks:        float,
        model_answer:     str = "",
    ) -> list:
        """
        Returns a list of criteria dicts:
          [
            {
              "criterion": "Short name",
              "details":   "What the student must do to earn these marks",
              "max_marks": 3.0,
              "required":  True
            },
            ...
          ]
        All max_marks values sum to max_marks.
        """
        level = cognitive_level.upper() if cognitive_level else "C2"
        bloom = BLOOM_TAXONOMY.get(level, BLOOM_TAXONOMY["C2"])


        model_answer_section = (
            f"MODEL ANSWER (reference only):\n{model_answer}"
            if model_answer
            else ""
        )
        prompt = f"""
You are an expert OBE rubric designer. Create specific, measurable marking criteria for the question below.

QUESTION:
{question_text}

TOTAL MARKS: {max_marks}
{model_answer_section}

COURSE LEARNING OUTCOME (CLO):
{clo_description}

COGNITIVE LEVEL: {level} — {bloom['name']}
Description  : {bloom['description']}
Action verbs : {bloom['verbs']}
Expectation  : {bloom['expectation']}
Grading hint : {bloom['guidance']}

DESIGN RULES:
1. Create 2-5 criteria whose marks SUM TO EXACTLY {max_marks}.
2. Every criterion must be SPECIFIC and MEASURABLE — no vague wording.
3. Criteria must target cognitive level {level} ({bloom['name']}). Do not demand higher or lower levels.
4. Write each details string from the GRADER'S view: "Student must …"
5. Mark splits must be in increments of 0.5.
6. Double-check: sum of all max_marks must equal {max_marks}.

OUTPUT — a JSON ARRAY only, no object wrapper, no markdown, no explanation:
[
  {{
    "criterion": "Short criterion label (3-5 words)",
    "details": "Detailed description of what the student must demonstrate.",
    "max_marks": <float>,
    "required": true
  }}
]
"""
        try:
            resp = self.client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model=self.model,
                temperature=0.3,
            )

            raw = resp.choices[0].message.content or "[]"
            raw = raw.strip()

            # Strip markdown fences if present
            if raw.startswith("```"):
                raw = re.sub(r"^```json|^```|```$", "", raw, flags=re.MULTILINE).strip()

            criteria = json.loads(raw)

            # If LLM wrapped in an object, unwrap
            if isinstance(criteria, dict):
                for key in ("criteria", "rubric", "items", "marking_criteria"):
                    if key in criteria and isinstance(criteria[key], list):
                        criteria = criteria[key]
                        break
                else:
                    return self._fallback(max_marks)

            if not isinstance(criteria, list) or len(criteria) == 0:
                return self._fallback(max_marks)

            # Fix mark sum if LLM drifted
            total = sum(float(c.get("max_marks", 0)) for c in criteria)
            if total > 0 and abs(total - max_marks) > 0.01:
                scale = max_marks / total
                for c in criteria:
                    c["max_marks"] = round(float(c.get("max_marks", 0)) * scale * 2) / 2

            # Ensure required field exists
            for c in criteria:
                if "required" not in c:
                    c["required"] = True
                c["max_marks"] = float(c.get("max_marks", 0))

            return criteria

        except Exception as e:
            print(f"❌ Rubric generation error: {e}")
            return self._fallback(max_marks)

    def _fallback(self, max_marks: float) -> list:
        """Basic fallback if LLM fails."""
        half = round(max_marks / 2 * 2) / 2
        other = max_marks - half
        return [
            {
                "criterion": "Conceptual Accuracy",
                "details":   "Student demonstrates correct understanding of the core concept.",
                "max_marks": half,
                "required":  True,
            },
            {
                "criterion": "Completeness",
                "details":   "Student provides a complete answer covering all required aspects.",
                "max_marks": other,
                "required":  True,
            },
        ]
