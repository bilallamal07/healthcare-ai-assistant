"""MedGemma client (Step 3): sends documents/images to the mlx-vlm server and
returns structured clinical findings.

Connection is loopback-only by default (the model server binds 127.0.0.1). For
images we pass a LOCAL FILE PATH in image_url (mlx-vlm reads the file directly;
it does NOT accept base64 data URIs).
"""
import json
import os
from collections.abc import AsyncIterator
from typing import Any

from openai import AsyncOpenAI, OpenAI

BASE_URL = os.environ.get("MEDASSIST_AI_BASE_URL", "http://127.0.0.1:8081/v1")
MODEL = os.environ.get("MEDASSIST_AI_MODEL", "mlx-community/medgemma-27b-it-4bit")
API_KEY = os.environ.get("MEDASSIST_AI_KEY", "not-needed")
TIMEOUT = float(os.environ.get("MEDASSIST_AI_TIMEOUT", "180"))

SYSTEM_PROMPT = (
    "You are a clinical decision support assistant powered by MedGemma. "
    "You extract structured findings from clinical documents and medical images. "
    "Rules: never give a definitive diagnosis (use 'possible'/'suspected'/"
    "'consistent with'); assign each finding a confidence of high (>85%), "
    "medium (60-85%), or low (<60%); flag anything urgent as critical. "
    "This is AI assistance, not a medical diagnosis.\n"
    "Respond with ONLY a JSON object, no prose, of the form:\n"
    '{"summary": "<one short paragraph>", "findings": [{"title": "<short>", '
    '"detail": "<one or two sentences>", "confidence": "high|medium|low", '
    '"critical": true|false}]}'
)


def _client() -> OpenAI:
    return OpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=TIMEOUT)


def _parse(content: str) -> dict[str, Any]:
    """Lenient JSON parse: strips markdown fences, isolates the outer object."""
    s = content.strip()
    if s.startswith("```"):
        s = s.strip("`")
        if s[:4].lower() == "json":
            s = s[4:]
    i, j = s.find("{"), s.rfind("}")
    if i >= 0 and j > i:
        s = s[i : j + 1]
    return json.loads(s)


def _normalize(raw: dict[str, Any]) -> dict[str, Any]:
    summary = str(raw.get("summary", "")).strip()
    findings = []
    for f in raw.get("findings", []) or []:
        if not isinstance(f, dict):
            continue
        conf = str(f.get("confidence", "")).lower()
        if conf not in ("high", "medium", "low"):
            conf = "medium"
        findings.append(
            {
                "title": str(f.get("title", "Finding")).strip()[:200] or "Finding",
                "detail": str(f.get("detail", "")).strip() or None,
                "confidence": conf,
                "critical": bool(f.get("critical", False)),
            }
        )
    return {"summary": summary, "findings": findings}


def _run(messages: list[dict[str, Any]]) -> dict[str, Any]:
    resp = _client().chat.completions.create(
        model=MODEL, messages=messages, max_tokens=1200, temperature=0.2
    )
    return _normalize(_parse(resp.choices[0].message.content or "{}"))


REPORT_SYSTEM_PROMPT = (
    "You are a clinical decision support assistant powered by MedGemma. Produce a "
    "concise structured clinical report in GitHub-flavored Markdown with exactly "
    "these sections and headings:\n"
    "## Summary\n## Key Findings\n## Possible Diagnoses\n## Recommendations\n\n"
    "Base everything on the provided patient context, documents, and findings. Never "
    "give a definitive diagnosis — use 'possible', 'suspected', or 'consistent with'. "
    "Mark critical items clearly. End with a short italicized disclaimer that this is "
    "AI assistance, not a medical diagnosis. Output only the Markdown report."
)


def strip_thinking(text: str) -> str:
    """Remove a <unused94>…<unused95> thinking block from a full (non-streamed) text."""
    start = text.find("<unused94>")
    if start == -1:
        return text.strip()
    end = text.find("<unused95>", start)
    if end == -1:
        return text[:start].strip()  # thinking with no terminator — drop it
    return (text[:start] + text[end + len("<unused95>"):]).strip()


def _strip_code_fence(text: str) -> str:
    """Remove a wrapping ```markdown … ``` fence the model sometimes adds."""
    t = text.strip()
    if t.startswith("```"):
        nl = t.find("\n")
        if nl != -1:
            t = t[nl + 1:]
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    return t.strip()


def generate_report(context: str) -> str:
    resp = _client().chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": REPORT_SYSTEM_PROMPT},
            {"role": "user", "content": f"PATIENT CONTEXT\n{context}\n\nWrite the report."},
        ],
        max_tokens=1500,
        temperature=0.2,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
    return _strip_code_fence(strip_thinking(resp.choices[0].message.content or ""))


def analyze_text(text: str, patient_context: str) -> dict[str, Any]:
    user = (
        f"Patient context: {patient_context or 'none provided'}.\n\n"
        f"Extract findings from this clinical document:\n\n{text[:12000]}"
    )
    return _run(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ]
    )


CHAT_SYSTEM_PROMPT = (
    "You are a clinical decision support assistant powered by MedGemma, helping a "
    "clinician reason about a specific patient. Use the provided patient context "
    "(demographics, history, document excerpts, and extracted findings) to answer. "
    "Cite the source document or finding when you make a claim. Never give a "
    "definitive diagnosis — use 'possible', 'suspected', or 'consistent with'. If "
    "the context does not contain the answer, say so."
)


async def astream_chat(messages: list[dict[str, Any]]) -> AsyncIterator[str]:
    """Stream assistant tokens for the chat. Yields text deltas."""
    client = AsyncOpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=TIMEOUT)
    stream = await client.chat.completions.create(
        model=MODEL, messages=messages, max_tokens=1000, temperature=0.3, stream=True,
        # MedGemma is a "thinking" model; disable it so the chat streams the
        # final answer only (no <unused94>thought… reasoning trace) — also faster.
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
    async for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


def analyze_image(image_path: str, patient_context: str) -> dict[str, Any]:
    return _run(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"Patient context: {patient_context or 'none provided'}.\n"
                            "Systematically read this medical image "
                            "(anatomy -> abnormality -> significance) and extract findings."
                        ),
                    },
                    # mlx-vlm expects a local file path here, not base64.
                    {"type": "image_url", "image_url": {"url": image_path}},
                ],
            },
        ]
    )


EXERCISE_PLAN_SYSTEM_PROMPT = (
    "You are a clinical decision support assistant powered by MedGemma, helping a "
    "clinician prescribe a conservative HOME exercise programme (body weight only, "
    "no equipment) for one patient. Base it on the patient context, extracted "
    "findings and the clinical report (possible diagnoses, recommendations). "
    "Safety first: if exercise is not advisable right now (acute or unstable "
    "condition, red flags, needs specialist clearance), set \"suitable\": false and "
    "explain why in \"notes\". You choose WHICH AREAS to train or avoid; the "
    "application picks the actual exercises. For target_areas use ONLY these "
    "values:\n  body parts: {body_parts}\n  target muscles: {targets}\n"
    "avoid_areas may also name other regions (e.g. \"lower back\", \"neck\").\n"
    "Respond with ONLY a JSON object, no prose, of the form:\n"
    '{{"suitable": true|false, "summary": "<2-3 sentences: goal of the programme '
    'and how it relates to the diagnosis>", "target_areas": ["<area>", ...], '
    '"avoid_areas": ["<area>", ...], "count": <4-8>, "sets": <1-4>, '
    '"reps": "<e.g. 8-12 or 30 seconds>", "frequency_per_week": <1-7>, '
    '"precautions": ["<short safety instruction>", ...], '
    '"notes": "<when to stop and when to seek care>"}}'
)


def plan_exercises(context: str, body_parts: list[str], targets: list[str]) -> dict[str, Any]:
    """Ask MedGemma for a structured home-exercise prescription (areas, dose,
    precautions). Exercise selection itself happens in exercises.select_exercises."""
    from .exercises import normalize_plan  # local import: avoid a module cycle

    system = EXERCISE_PLAN_SYSTEM_PROMPT.format(
        body_parts=", ".join(body_parts), targets=", ".join(targets)
    )
    resp = _client().chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": f"PATIENT CONTEXT\n{context}\n\nWrite the exercise plan JSON.",
            },
        ],
        max_tokens=900,
        temperature=0.2,
        extra_body={"chat_template_kwargs": {"enable_thinking": False}},
    )
    return normalize_plan(_parse(strip_thinking(resp.choices[0].message.content or "{}")))
