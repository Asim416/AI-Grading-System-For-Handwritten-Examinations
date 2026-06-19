import os
from dotenv import load_dotenv
load_dotenv()



"""
llm_config.py
=============
Centralised LLM provider configuration.
Every module (OCR segmentation, text cleaning, grading, CLO extraction,
rubric generation) imports get_llm_client() from here instead of
constructing its own Groq/OpenAI client.

To switch providers, change USE_PROVIDER below — nothing else needs editing.
"""
from openai import OpenAI
from groq import Groq

# ── Provider Selection ──────────────────────────────────────────────
USE_PROVIDER = "openrouter"   # "openrouter" (DeepSeek) or "groq" (Llama)


# ── OpenRouter / DeepSeek Config ────────────────────────────────────
OPENROUTER_API_KEY = os.getenv("OPENROUTER_KEY")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_MODEL    = "deepseek/deepseek-chat-v3-0324"   # DeepSeek V3

# ── Groq / Llama Config (kept for easy fallback/comparison) ─────────
GROQ_API_KEY = os.getenv("GROQ_KEY")
GROQ_MODEL   = "llama-3.3-70b-versatile"


def get_llm_client():
    """Returns (client, model_name) based on USE_PROVIDER above."""
    if USE_PROVIDER == "openrouter":
        client = OpenAI(
            base_url=OPENROUTER_BASE_URL,
            api_key=OPENROUTER_API_KEY,
            default_headers={
                "HTTP-Referer": "https://ai-grading-system.local",
                "X-Title": "AI Grading System",
            },
        )
        return client, OPENROUTER_MODEL
    else:
        client = Groq(api_key=GROQ_API_KEY)
        return client, GROQ_MODEL