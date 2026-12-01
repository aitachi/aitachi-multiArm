"""Index only repairs with a subsequently accepted physical outcome."""

import json


def remember(db, result):
    if result["task"] != "handoff_store" or not result["success"]:
        return
    for item in result.get("trace", []):
        if item["stage"] == "receiver_realign_pinch" and item["right"] and item["left"]:
            db.execute(
                "INSERT INTO repairs(task, fault, action, sample) VALUES (?,?,?,?)",
                (result["task"], "receiver_empty", "realign_pinch", json.dumps(item)),
            )


def recall(db, task):
    row = db.execute(
        """SELECT fault,action,COUNT(*) FROM repairs WHERE task=?
                     GROUP BY fault,action ORDER BY COUNT(*) DESC LIMIT 1""",
        (task,),
    ).fetchone()
    return dict(fault=row[0], action=row[1], accepted_examples=row[2]) if row else None
