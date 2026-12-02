from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from psycopg.types.json import Jsonb

from core.errors import DomainError
from domain.catalog import cards, scene
from domain.covers import SIDES, side_views


class Placement(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    flag_code: str = Field(pattern=r"^[A-Z][A-Z0-9-]{2,23}$")
    left_cm: int = Field(ge=0, le=115)
    right_cm: int = Field(ge=5, le=120)
    layer: Literal["front", "back"] = "front"


class LayoutForm(BaseModel):
    placements: list[Placement] = Field(min_length=2, max_length=6)


def active(conn, code):
    item = conn.execute(
        "SELECT * FROM presentation_turns WHERE scene_code=%s AND active", (code,),
    ).fetchone()
    if item is None:
        raise DomainError(404, "Flag scene has no arranged turn")
    return item


def layered(pieces):
    return [
        {"flag_code": piece.flag_code, "left_cm": piece.left_cm,
         "right_cm": piece.right_cm, "layer": piece.layer}
        for piece in pieces
    ]


def arrange(conn, code, form, actor):
    item = scene(conn, code, lock=True)
    marks = {card["code"] for card in cards(conn, item["deck_code"])}
    supplied = {piece.flag_code for piece in form.placements}
    if not supplied <= marks or len(supplied) != len(form.placements):
        raise DomainError(409, "Arrange distinct flags from this teaching deck")
    if any(piece.right_cm - piece.left_cm < 5 for piece in form.placements):
        raise DomainError(409, "Every flag footprint must span at least five model units")
    if any(first.left_cm >= second.left_cm for first, second in zip(form.placements, form.placements[1:])):
        raise DomainError(409, "Presentation order must follow increasing left markers")
    if any(
        min(high.right_cm, low.right_cm) > max(high.left_cm, low.left_cm)
        for high in form.placements for low in form.placements
        if high.flag_code < low.flag_code and high.layer == low.layer
    ):
        raise DomainError(409, "Flags sharing one layer must not overlap")
    prior = conn.execute(
        "SELECT * FROM presentation_turns WHERE scene_code=%s AND active", (code,),
    ).fetchone()
    turn = 1
    if prior:
        if prior["sealed_at"] is not None:
            raise DomainError(409, "A sealed flag layout is locked")
        turn = prior["revision"] + 1
        conn.execute("UPDATE presentation_turns SET active=false WHERE id=%s", (prior["id"],))
    current = conn.execute(
        """INSERT INTO presentation_turns (scene_code,deck_code,revision,arranged_by)
           VALUES (%s,%s,%s,%s) RETURNING *""", (code, item["deck_code"], turn, actor),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO visible_panels (turn_id,deck_code,ordinal,flag_code,left_cm,right_cm,layer)
               VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            [(current["id"], item["deck_code"], n, piece.flag_code, piece.left_cm, piece.right_cm, piece.layer)
             for n, piece in enumerate(form.placements, 1)],
        )
    carried = carry_witnesses(conn, prior, current, side_views(layered(form.placements))) if prior else []
    return {**current, "carried_witnesses": carried}


def carry_witnesses(conn, prior, current, views):
    kept = []
    for side in SIDES:
        witness = conn.execute(
            "SELECT * FROM side_witnesses WHERE turn_id=%s AND side=%s", (prior["id"], side),
        ).fetchone()
        if witness is None or witness["read_flags"] != views[side]["visible"]:
            continue
        kept.append(conn.execute(
            """INSERT INTO side_witnesses (turn_id,side,teacher,read_flags,signed_at,carried_from)
               VALUES (%s,%s,%s,%s,%s,%s) RETURNING *""",
            (current["id"], side, witness["teacher"], Jsonb(witness["read_flags"]),
             witness["signed_at"], witness["carried_from"] or prior["id"]),
        ).fetchone())
    return kept


def mounted(conn, turn_id):
    return conn.execute(
        """SELECT p.*,f.hue,f.emblem FROM visible_panels p JOIN practice_flags f ON f.code=p.flag_code
           WHERE p.turn_id=%s ORDER BY p.ordinal""", (turn_id,),
    ).fetchall()
