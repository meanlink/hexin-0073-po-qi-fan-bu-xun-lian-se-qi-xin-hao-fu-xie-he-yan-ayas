from typing import Literal

from pydantic import BaseModel, Field
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.arrangements import active, mounted
from domain.catalog import scene
from domain.evidence import reading, seal_if_complete


class WitnessForm(BaseModel):
    turn_id: int = Field(gt=0)
    side: Literal["front", "back"]
    read_flags: list[str] = Field(min_length=2, max_length=6)


def present(conn, code, form, actor):
    scene(conn, code, lock=True)
    current = active(conn, code)
    if current["id"] != form.turn_id:
        raise DomainError(409, "Only the newest visible arrangement can be witnessed")
    report = reading(conn, current["id"])
    if report["disposition"] != "awaiting_witness":
        raise DomainError(409, "Occluded or mismatched flag presentations must be rearranged")
    side_report = next(part for part in report["sides"] if part["side"] == form.side)
    if form.read_flags != side_report["read_flags"]:
        raise DomainError(409, "Witnessed face order must match the independently read flag sequence")
    existing = conn.execute(
        "SELECT * FROM side_witnesses WHERE turn_id=%s AND side=%s", (current["id"], form.side),
    ).fetchone()
    if existing is not None:
        if existing["teacher"] == actor and existing["read_flags"] == form.read_flags:
            return {**existing, "sealed": current["sealed_at"] is not None}
        raise DomainError(409, "This side already keeps a different instructor signature")
    if conn.execute(
        "SELECT 1 FROM side_witnesses WHERE turn_id=%s AND teacher=%s", (current["id"], actor),
    ).fetchone():
        raise DomainError(409, "Two different instructors must witness the two sides")
    witness = conn.execute(
        "INSERT INTO side_witnesses (turn_id,side,teacher,read_flags) VALUES (%s,%s,%s,%s) RETURNING *",
        (current["id"], form.side, actor, Jsonb(form.read_flags)),
    ).fetchone()
    seal_if_complete(conn, current["id"])
    sealed = conn.execute(
        "SELECT sealed_at FROM presentation_turns WHERE id=%s", (current["id"],),
    ).fetchone()["sealed_at"]
    return {**witness, "sealed": sealed is not None}


def catalogue(conn, code):
    item = scene(conn, code)
    turns = conn.execute(
        "SELECT * FROM presentation_turns WHERE scene_code=%s ORDER BY revision", (code,),
    ).fetchall()
    history = []
    for turn in turns:
        report = conn.execute(
            "SELECT * FROM cue_readings WHERE turn_id=%s", (turn["id"],),
        ).fetchone()
        if report is not None:
            sides = conn.execute(
                "SELECT * FROM side_readings WHERE turn_id=%s ORDER BY side", (turn["id"],),
            ).fetchall()
            report = {**report, "sides": sides}
        witnesses = conn.execute(
            "SELECT * FROM side_witnesses WHERE turn_id=%s ORDER BY side", (turn["id"],),
        ).fetchall()
        history.append({
            **turn, "panels": mounted(conn, turn["id"]), "reading": report, "witnesses": witnesses,
        })
    return {**item, "turns": history}
