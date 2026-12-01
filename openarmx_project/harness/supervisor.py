"""Supervise one disposable simulation process per attempt (Linux)."""
from .faults import classify
import json
import math
import os
from pathlib import Path
import selectors
import sqlite3
import subprocess
import sys
import time


def monitor(command, request, timeout, stall):
    start = progress = time.monotonic()
    child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    with child, selectors.DefaultSelector() as selector:
        try:
            child.stdin.write(json.dumps(request).encode() + b"\n")
            child.stdin.close()
            selector.register(child.stdout, selectors.EVENT_READ)
            buffer = b""
            result = None
            while True:
                from .health import notify
                notify("WATCHDOG=1")
                now = time.monotonic()
                if now - start >= timeout:
                    raise TimeoutError("total execution deadline")
                if now - progress >= stall:
                    raise TimeoutError("no inference or DDS progress")
                if not selector.select(min(0.25, stall, timeout)):
                    continue
                data = os.read(child.stdout.fileno(), 65536)
                if not data:
                    code = child.wait(timeout=max(0.01, min(timeout - (time.monotonic() - start), stall)))
                    if code or result is None:
                        raise RuntimeError(f"worker exited {code} without accepted result")
                    return result
                buffer += data
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    msg = json.loads(line)
                    if "error" in msg:
                        raise RuntimeError(msg["error"])
                    if "progress" in msg:
                        progress = time.monotonic()
                    if "result" in msg:
                        result = msg["result"]
        finally:
            if child.poll() is None:
                child.kill()


class Supervisor:
    def __init__(self, memory, run_id, config, attempts, timeout, stall):
        if attempts < 1 or not all(math.isfinite(v) and v > 0 for v in (timeout, stall)):
            raise ValueError("attempt count and deadlines must be positive")
        self.db = sqlite3.connect(str(memory) + ".attempts.sqlite")
        self.db.execute("""CREATE TABLE IF NOT EXISTS attempts
            (run TEXT, step INTEGER, number INTEGER, status TEXT, detail TEXT,
             started REAL, ended REAL, PRIMARY KEY(run,step,number))""")
        self.command = [sys.executable, "-m", "openarmx_project.harness.worker", str(Path(config))]
        self.run_id, self.attempts = run_id, attempts
        self.timeout, self.stall = timeout, stall

    def __call__(self, request):
        key = self.run_id, request["step"]
        with self.db:
            self.db.execute("""UPDATE attempts SET status='interrupted',ended=?
                WHERE run=? AND step=? AND status='running'""", (time.time(), *key))
        rows = self.db.execute("SELECT number,status,detail FROM attempts WHERE run=? AND step=? ORDER BY number", key).fetchall()
        if rows and rows[-1][1] == "accepted":
            return json.loads(rows[-1][2])
        last_error = rows[-1][2] if rows else ""
        for number in range(len(rows) + 1, self.attempts + 1):
            with self.db:
                self.db.execute("INSERT INTO attempts VALUES (?,?,?,'running','',?,NULL)",
                                (*key, number, time.time()))
            try:
                attempt_request = dict(request)
                # Resume transport interruptions; invalidate snapshots of a failed physical outcome.
                if "stage_directory" in request:
                    epoch = self.db.execute("""SELECT COUNT(*) FROM attempts
                        WHERE run=? AND step=? AND status IN ('task_failed','worker_error','tracking_deviation','grasp_lost','drawer_blocked')""", key).fetchone()[0]
                    attempt_request["stage_directory"] += f".epoch{epoch}"
                row = monitor(self.command, attempt_request, self.timeout, self.stall)
                from .loop import accepted
                if not accepted(request, row):
                    raise RuntimeError("task acceptance failed: " + json.dumps(row))
            except (RuntimeError, TimeoutError, ValueError, OSError, subprocess.SubprocessError) as exc:
                status, detail = classify(str(exc)), str(exc)
                last_error = detail
            else:
                status, detail = "accepted", json.dumps(row)
            with self.db:
                self.db.execute("UPDATE attempts SET status=?,detail=?,ended=? WHERE run=? AND step=? AND number=?",
                                (status, detail, time.time(), *key, number))
            if status in ("configuration", "model_output"):
                raise RuntimeError(f"Worker input or configuration requires correction: {detail}")
            if status == "accepted":
                return row
        raise RuntimeError(f"Attempt budget exhausted for step {key[1]}: {last_error}")
