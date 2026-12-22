"""Step 7 optional local study search: SQLite FTS5 cross-workspace index + local Ollama client.

100% zero-cost and strictly local (http://127.0.0.1:11434).
No paid APIs, no cloud embeddings, no external network calls.
"""

from __future__ import annotations

import sqlite3
from typing import Any

import httpx

OLLAMA_LOCAL_URL = "http://127.0.0.1:11434"


def ensure_fts_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS study_pages_fts USING fts5(
            project_id UNINDEXED,
            page_number UNINDEXED,
            source_display_name UNINDEXED,
            content
        );
        """
    )


def index_project_pages(
    conn: sqlite3.Connection,
    project_id: str,
    pages: list[dict[str, Any]],
) -> int:
    """Opt-in replace index for one workspace in SQLite FTS5."""
    ensure_fts_schema(conn)
    conn.execute("DELETE FROM study_pages_fts WHERE project_id = ?", (project_id,))
    rows = []
    for p in pages:
        content = (p.get("content") or "").strip()
        if not content:
            continue
        rows.append((project_id, str(p["page_number"]), str(p["source_display_name"]), content))
    if rows:
        conn.executemany(
            "INSERT INTO study_pages_fts (project_id, page_number, source_display_name, content) VALUES (?, ?, ?, ?)",
            rows,
        )
    return len(rows)


def remove_project_from_index(conn: sqlite3.Connection, project_id: str) -> None:
    ensure_fts_schema(conn)
    conn.execute("DELETE FROM study_pages_fts WHERE project_id = ?", (project_id,))


def get_index_stats(conn: sqlite3.Connection) -> dict[str, int]:
    ensure_fts_schema(conn)
    row = conn.execute(
        "SELECT COUNT(*) AS pages, COUNT(DISTINCT project_id) AS projects FROM study_pages_fts"
    ).fetchone()
    return {
        "indexed_pages": int(row["pages"] if row else 0),
        "indexed_projects": int(row["projects"] if row else 0),
    }


def _sanitize_fts_query(raw: str) -> str:
    tokens = [t.strip() for t in (raw or "").replace('"', " ").split() if t.strip()]
    return " ".join(f'"{t}"' for t in tokens[:12])


def search_study_index(
    conn: sqlite3.Connection,
    query: str,
    limit: int = 8,
) -> list[dict[str, Any]]:
    ensure_fts_schema(conn)
    fts_q = _sanitize_fts_query(query)
    if not fts_q:
        return []
    rows = conn.execute(
        """
        SELECT project_id, page_number, source_display_name,
               snippet(study_pages_fts, 3, '[', ']', '...', 18) AS snippet,
               content
        FROM study_pages_fts
        WHERE study_pages_fts MATCH ?
        ORDER BY bm25(study_pages_fts)
        LIMIT ?
        """,
        (fts_q, max(1, min(limit, 30))),
    ).fetchall()
    return [
        {
            "project_id": r["project_id"],
            "page_number": int(r["page_number"]),
            "source_display_name": r["source_display_name"],
            "snippet": r["snippet"],
            "content": r["content"][:1200],
        }
        for r in rows
    ]


def check_ollama_status(base_url: str = OLLAMA_LOCAL_URL) -> dict[str, Any]:
    """Probe local Ollama daemon cleanly without failing when offline/not installed."""
    try:
        res = httpx.get(f"{base_url}/api/tags", timeout=1.5)
        if res.status_code == 200:
            models = [m.get("name", "") for m in res.json().get("models", []) if m.get("name")]
            return {"available": True, "url": base_url, "models": models}
    except Exception:
        pass
    return {"available": False, "url": base_url, "models": []}


def ask_local_ollama(
    question: str,
    citations: list[dict[str, Any]],
    model: str | None = None,
    base_url: str = OLLAMA_LOCAL_URL,
) -> dict[str, Any]:
    """Generate a grounded, page-cited answer using a local Ollama model.

    Always abstains when retrieved evidence is empty.
    """
    if not citations:
        return {
            "answered": False,
            "abstained": True,
            "reason": "No matching evidence found in opted-in study notes. Index more documents or rephrase.",
            "answer": None,
            "citations": [],
        }

    status = check_ollama_status(base_url)
    if not status["available"] or not status["models"]:
        return {
            "answered": False,
            "abstained": True,
            "reason": (
                "Local Ollama server is not running or has no pulled models. "
                "Start Ollama and run e.g. 'ollama pull llama3.2:1b'. "
                "Matching page citations are still returned below."
            ),
            "answer": None,
            "citations": [
                {
                    "project_id": c["project_id"],
                    "page_number": c["page_number"],
                    "source_display_name": c["source_display_name"],
                    "snippet": c["snippet"],
                }
                for c in citations
            ],
        }

    chosen_model = model if (model and model in status["models"]) else status["models"][0]
    context_blocks = [
        f"[{c['source_display_name']} — Page {c['page_number']}]\n{c['content']}"
        for c in citations[:4]
    ]
    prompt = (
        "Answer the student's question concisely using ONLY the provided page excerpts. "
        "Cite the exact source filename and page number in brackets. "
        "If the excerpts do not contain the answer, say you do not have enough evidence.\n\n"
        + "\n\n".join(context_blocks)
        + f"\n\nQuestion: {question}\nAnswer:"
    )

    try:
        res = httpx.post(
            f"{base_url}/api/generate",
            json={"model": chosen_model, "prompt": prompt, "stream": False},
            timeout=30.0,
        )
        res.raise_for_status()
        answer_text = (res.json().get("response") or "").strip()
        return {
            "answered": True,
            "abstained": False,
            "model": chosen_model,
            "answer": answer_text,
            "citations": [
                {
                    "project_id": c["project_id"],
                    "page_number": c["page_number"],
                    "source_display_name": c["source_display_name"],
                    "snippet": c["snippet"],
                }
                for c in citations
            ],
        }
    except Exception as exc:
        return {
            "answered": False,
            "abstained": True,
            "reason": f"Local Ollama call failed ({type(exc).__name__}). Returning retrieved citations only.",
            "answer": None,
            "citations": [
                {
                    "project_id": c["project_id"],
                    "page_number": c["page_number"],
                    "source_display_name": c["source_display_name"],
                    "snippet": c["snippet"],
                }
                for c in citations
            ],
        }
