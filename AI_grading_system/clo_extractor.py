"""
clo_extractor.py
================
Reads a teacher-uploaded CLO/PLO course document (PDF) and
extracts structured OBE data using an LLM.

Usage:
    extractor = CLOExtractor()
    result = extractor.extract_from_pdf(pdf_bytes)
    # result = {"clos": [...], "plos": [...], "clo_plo_mapping": [...]}
"""

import json
import fitz           # PyMuPDF – already in requirements
import re
from groq import Groq

# ── Config ──────────────────────────────────────────────────────────────────
# (kept for reference only — actual client now comes from llm_config.py)


# Bloom's taxonomy mapping for normalisation
BLOOM_KEYWORD_MAP = {
    # C1 – Remembering
    "remember": "C1", "recall": "C1", "memorize": "C1", "list": "C1",
    "define": "C1", "identify": "C1", "name": "C1",
    # C2 – Understanding
    "understand": "C2", "explain": "C2", "describe": "C2", "summarize": "C2",
    "interpret": "C2", "classify": "C2", "paraphrase": "C2",
    # C3 – Applying
    "apply": "C3", "use": "C3", "implement": "C3", "solve": "C3",
    "demonstrate": "C3", "execute": "C3", "calculate": "C3",
    # C4 – Analyzing
    "analyze": "C4", "analyse": "C4", "compare": "C4", "differentiate": "C4",
    "examine": "C4", "break down": "C4", "attribute": "C4",
    # C5 – Evaluating
    "evaluate": "C5", "assess": "C5", "judge": "C5", "justify": "C5",
    "critique": "C5", "argue": "C5", "defend": "C5",
    # C6 – Creating
    "create": "C6", "design": "C6", "construct": "C6", "formulate": "C6",
    "develop": "C6", "produce": "C6", "plan": "C6",
}


def _normalize_cognitive_level(raw: str) -> str:
    """
    Converts any representation of a cognitive level into C1-C6.
    Handles: "C1", "1", "L1", "Remember", "Bloom 2", etc.
    """
    if not raw:
        return "C1"
    raw = str(raw).strip()

    # Already in C-format
    if re.match(r"^[Cc][1-6]$", raw):
        return raw.upper()

    # Plain integer
    if re.match(r"^[1-6]$", raw):
        return f"C{raw}"

    # L-format: L1, L2 …
    m = re.match(r"^[Ll]([1-6])$", raw)
    if m:
        return f"C{m.group(1)}"

    # Bloom keyword
    lower = raw.lower()
    for keyword, code in BLOOM_KEYWORD_MAP.items():
        if keyword in lower:
            return code

    # Fallback
    return "C1"


class CLOExtractor:
    def __init__(self, api_key: str = None):
        from llm_config import get_llm_client
        self.client, self.model = get_llm_client()

    # ── Step 1: PDF → plain text ─────────────────────────────────────────────
    def extract_text_from_pdf(self, pdf_bytes: bytes) -> str:
        """Extract full text from PDF bytes using PyMuPDF."""
        try:
            doc  = fitz.open(stream=pdf_bytes, filetype="pdf")
            text = ""
            for page in doc:
                text += f"\n\n--- Page {page.number + 1} ---\n"
                text += page.get_text()
            doc.close()
            return text.strip()
        except Exception as e:
            print(f"❌ PDF text extraction error: {e}")
            return ""

    # ── Step 2: text → structured JSON via LLM ───────────────────────────────
    def extract_from_text(self, document_text: str) -> dict:
        """Send document text to LLM and parse CLO/PLO structure."""

        prompt = f"""
You are an expert academic document parser specialising in OBE (Outcome Based Education).

Extract Course Learning Outcomes (CLOs), Program Learning Outcomes (PLOs),
their CLO→PLO mappings, and emphasis levels from the document below.

DOCUMENT:
-----------
{document_text}
-----------

RULES:
1. Extract every CLO: its number, full description, and cognitive/Bloom's level.
2. Cognitive level should be ONE of: C1 C2 C3 C4 C5 C6
   - If given as a word (Understand, Apply …) or number (1, 2 …), convert to C1-C6.
3. Extract every PLO: its number and full description.
4. Extract CLO→PLO mappings (which CLO maps to which PLO).
5. Extract "level of emphasis" per PLO if shown (1=High, 2=Medium, 3=Low).
   If not stated, default to 1 (High).
6. If a field is truly absent, use a sensible default; never skip a row.

OUTPUT — strict JSON, no markdown, no explanation:
{{
  "clos": [
    {{"clo_no": 1, "description": "...", "cognitive_level": "C2"}}
  ],
  "plos": [
    {{"plo_no": 1, "description": "...", "level_of_emphasis": 1}}
  ],
  "clo_plo_mapping": [
    {{"clo_no": 1, "plo_no": 1}}
  ]
}}
"""
        try:
            resp = self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are a JSON-only API. Output valid JSON and nothing else."},
                    {"role": "user",   "content": prompt},
                ],
                model=self.model,
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            raw    = resp.choices[0].message.content or "{}"
            result = json.loads(raw)

            # Normalise cognitive levels returned by the LLM
            for clo in result.get("clos", []):
                clo["cognitive_level"] = _normalize_cognitive_level(
                    clo.get("cognitive_level", "C1")
                )

            return result

        except Exception as e:
            print(f"❌ CLO extraction LLM error: {e}")
            return {"clos": [], "plos": [], "clo_plo_mapping": []}

    # ── Main entry point ─────────────────────────────────────────────────────
    def extract_from_pdf(self, pdf_bytes: bytes) -> dict:
        """
        Full pipeline: PDF bytes → structured CLO/PLO dict.

        Returns:
            {
                "clos":           [ {clo_no, description, cognitive_level}, … ],
                "plos":           [ {plo_no, description, level_of_emphasis}, … ],
                "clo_plo_mapping":[ {clo_no, plo_no}, … ],
                "error":          None | "message"
            }
        """
        text = self.extract_text_from_pdf(pdf_bytes)
        if not text:
            return {
                "clos": [], "plos": [], "clo_plo_mapping": [],
                "error": "Could not extract text from the uploaded PDF."
            }

        result = self.extract_from_text(text)
        result["error"] = None
        return result
