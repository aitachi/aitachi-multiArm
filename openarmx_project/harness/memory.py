import fcntl
import hashlib
from pathlib import Path
import json
import sqlite3
from contextlib import contextmanager


class Memory:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.db = sqlite3.connect(path, timeout=60)
        self.db.execute("CREATE TABLE IF NOT EXISTS repairs (task TEXT,fault TEXT,action TEXT,sample TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, context TEXT NOT NULL)")

    @contextmanager
    def run_lock(self, run_id):
        suffix = hashlib.sha256(run_id.encode()).hexdigest()
        with Path(str(self.path) + "." + suffix + ".lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError("This run is already active") from exc
            yield

    @contextmanager
    def checkpoint(self, run_id):
        # Serialize resume calls through execution and checkpoint publication.
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT context FROM runs WHERE id=?", (run_id,)).fetchone()
            context = json.loads(row[0]) if row else {}
            yield context
            self.db.execute("INSERT OR REPLACE INTO runs VALUES (?,?)",
                            (run_id, json.dumps(context, ensure_ascii=False)))
