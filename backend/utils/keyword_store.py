"""The paper library: chunks in SQLite, searched by keyword (FTS5, ranked with BM25).

Nothing here calls a model or the network.
"""
import json
import re
import sqlite3
from contextlib import closing

from langchain_core.documents import Document

# Words too common to say anything about a topic
STOPWORDS = set("""a about an and are as at be been between both but by can could do does
for from has have how if in into is it its may might more most no not of on or our such
than that the their them then there these they this those through to use used using was we
were what when where which while who why will with would""".split())
# Enough for a whole proposal used as the query
MAX_TERMS = 200

SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks(
    id INTEGER PRIMARY KEY, title TEXT, source TEXT, url TEXT, text TEXT UNIQUE, metadata TEXT
);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    title, text, content='chunks', content_rowid='id', tokenize='porter unicode61'
);
CREATE TRIGGER IF NOT EXISTS chunks_added AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts(rowid, title, text) VALUES (new.id, new.title, new.text);
END;
CREATE TRIGGER IF NOT EXISTS chunks_removed AFTER DELETE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, title, text) VALUES ('delete', old.id, old.title, old.text);
END;
"""
FIELDS = ("title", "source", "url")


def _match_expression(query):
    """Turn free text into an FTS5 query matching any of its meaningful words."""
    words = dict.fromkeys(re.findall(r"\w+", query.lower()))
    terms = [w for w in words if len(w) > 1 and w not in STOPWORDS]
    return " OR ".join(f'"{w}"' for w in terms[:MAX_TERMS])


def _condition(where):
    """SQL for the filters the app uses: {field: {"$in": values}}, or "$or" of those."""
    if "$or" in where:
        parts = [_condition(part) for part in where["$or"]]
        return "(" + " OR ".join(sql for sql, _ in parts) + ")", [v for _, values in parts for v in values]
    (field, test), = where.items()
    values = test["$in"]
    if field not in FIELDS:
        raise ValueError(f"Cannot filter on {field}")
    # One JSON parameter, so that a long list doesn't hit SQLite's limit on parameters
    return f"chunks.{field} IN (SELECT value FROM json_each(?))", [json.dumps(list(values))]


class KeywordStore:
    def __init__(self, path):
        self.path = path
        with closing(self._connect()) as db:
            db.executescript(SCHEMA)

    def _connect(self):
        # A new connection for each operation, as requests run on different threads
        return sqlite3.connect(self.path, timeout=30)

    def count(self):
        with closing(self._connect()) as db:
            return db.execute("SELECT count(*) FROM chunks").fetchone()[0]

    def add_documents(self, documents):
        """Add chunks, ignoring any whose text is already stored."""
        rows = [
            (*(str(d.metadata.get(field, "")) for field in FIELDS), d.page_content, json.dumps(d.metadata))
            for d in documents
        ]
        with closing(self._connect()) as db, db:
            db.executemany(
                "INSERT OR IGNORE INTO chunks(title, source, url, text, metadata) VALUES (?, ?, ?, ?, ?)", rows
            )

    def get(self, where=None):
        """Every chunk, or those passing the filter, as parallel lists."""
        sql, values = _condition(where) if where else ("1", [])
        with closing(self._connect()) as db:
            rows = db.execute(f"SELECT id, text, metadata FROM chunks WHERE {sql} ORDER BY id", values).fetchall()
        return {
            "ids": [row[0] for row in rows],
            "documents": [row[1] for row in rows],
            "metadatas": [json.loads(row[2]) for row in rows],
        }

    def search(self, query, k=5, where=None):
        """The k chunks that best match the words of the query, best first."""
        expression = _match_expression(query)
        if not expression:
            return []
        sql, values = _condition(where) if where else ("1", [])
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT chunks.text, chunks.metadata FROM chunks_fts JOIN chunks ON chunks.id = chunks_fts.rowid "
                f"WHERE chunks_fts MATCH ? AND {sql} ORDER BY bm25(chunks_fts) LIMIT ?",
                [expression, *values, k],
            ).fetchall()
        return [Document(page_content=text, metadata=json.loads(metadata)) for text, metadata in rows]

    def delete(self, ids):
        with closing(self._connect()) as db, db:
            db.executemany("DELETE FROM chunks WHERE id = ?", [(i,) for i in ids])
