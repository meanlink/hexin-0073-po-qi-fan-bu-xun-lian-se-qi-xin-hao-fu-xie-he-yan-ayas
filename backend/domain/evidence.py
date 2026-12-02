from hashlib import sha256
import json

from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.arrangements import active, mounted
from domain.catalog import scene
from domain.classifier import classify
from domain.covers import SIDES, side_views

MIN_SIDE_FLAGS = 2
CUE_THRESHOLD = 0.75


def reading(conn, identifier):
    row = conn.execute("SELECT * FROM cue_readings WHERE turn_id=%s", (identifier,)).fetchone()
    if row is None:
        raise DomainError(404, "Current layout has no visible cue report")
    sides = conn.execute(
        "SELECT * FROM side_readings WHERE turn_id=%s ORDER BY side", (identifier,),
    ).fetchall()
    return {**row, "sides": sides}


def examples(conn):
    return conn.execute("SELECT * FROM cue_examples ORDER BY ref LIMIT 120").fetchall()


def seal_if_complete(conn, identifier):
    witnesses = conn.execute(
        "SELECT side FROM side_witnesses WHERE turn_id=%s", (identifier,),
    ).fetchall()
    if {row["side"] for row in witnesses} == set(SIDES):
        conn.execute(
            "UPDATE presentation_turns SET sealed_at=now() WHERE id=%s AND sealed_at IS NULL",
            (identifier,),
        )


def score(conn, code, identifier):
    item = scene(conn, code, lock=True)
    if active(conn, code)["id"] != identifier:
        raise DomainError(409, "Flags changed after the cue check was queued")
    if conn.execute("SELECT 1 FROM cue_readings WHERE turn_id=%s", (identifier,)).fetchone():
        return reading(conn, identifier)
    panels = mounted(conn, identifier)
    views = side_views(panels)
    reference = examples(conn)
    sides = []
    for side in SIDES:
        order = views[side]["visible"]
        marks = [panel for panel in panels if panel["flag_code"] in order]
        cue, probability = classify(reference, marks)
        passed = (
            len(order) >= MIN_SIDE_FLAGS
            and cue == item["goal_cue"]
            and probability >= CUE_THRESHOLD
        )
        sides.append({
            "side": side, "read_flags": order, "hidden_flags": views[side]["hidden"],
            "inferred_cue": cue, "cue_probability": probability, "passed": passed,
        })
    valid = all(part["passed"] for part in sides)
    digest = sha256(json.dumps([reference, sides], sort_keys=True, default=str).encode()).hexdigest()
    report = conn.execute(
        """INSERT INTO cue_readings (turn_id,disposition,recipe_digest)
           VALUES (%s,%s,%s) RETURNING *""",
        (identifier, "awaiting_witness" if valid else "reposition", digest),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO side_readings
               (turn_id,side,read_flags,hidden_flags,inferred_cue,cue_probability,passed)
               VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            [(identifier, part["side"], Jsonb(part["read_flags"]), Jsonb(part["hidden_flags"]),
              part["inferred_cue"], part["cue_probability"], part["passed"]) for part in sides],
        )
    if valid:
        seal_if_complete(conn, identifier)
    return {**report, "sides": sides}
