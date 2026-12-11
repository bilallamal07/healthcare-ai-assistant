"""Shared case-context compilation (used by chat and report generation)."""
import aiosqlite

DOC_EXCERPT_CHARS = 1500


async def build_case_context(db: aiosqlite.Connection, case: aiosqlite.Row) -> str:
    c = dict(case)
    lines = ["PATIENT:"]
    demo = []
    if c.get("age") is not None:
        demo.append(f"age {c['age']}")
    if c.get("gender") and c["gender"] != "unspecified":
        demo.append(c["gender"])
    lines.append("  " + (", ".join(demo) if demo else "no demographics"))
    if c.get("brief_history"):
        lines.append(f"  History: {c['brief_history']}")

    docs = await (
        await db.execute(
            "SELECT filename, extracted_text FROM documents "
            "WHERE case_id = ? AND extracted_text IS NOT NULL ORDER BY created_at",
            (c["id"],),
        )
    ).fetchall()
    if docs:
        lines.append("\nDOCUMENTS:")
        for d in docs:
            excerpt = (d["extracted_text"] or "")[:DOC_EXCERPT_CHARS]
            lines.append(f"- {d['filename']}: {excerpt}")

    findings = await (
        await db.execute(
            "SELECT title, detail, confidence, is_critical FROM findings "
            "WHERE case_id = ? ORDER BY is_critical DESC, created_at",
            (c["id"],),
        )
    ).fetchall()
    if findings:
        lines.append("\nEXTRACTED FINDINGS:")
        for f in findings:
            tag = "[CRITICAL] " if f["is_critical"] else ""
            detail = f" — {f['detail']}" if f["detail"] else ""
            lines.append(f"- {tag}({f['confidence']}) {f['title']}{detail}")

    return "\n".join(lines)
