SIDES = ("front", "back")


def covered_span(shades, left, right):
    """Total width of [left, right] hidden by nearer same-view intervals."""
    hidden = 0
    for shade_left, shade_right in shades:
        span = min(right, shade_right) - max(left, shade_left)
        if span > 0:
            hidden += span
    return hidden


def side_views(panels):
    """Visible flag order per side, both read from the marked (low) end.

    Flags on the viewer's own layer hang in front and stay fully visible.
    A flag on the far layer is skipped when its exposed width is less than
    half of its full width.
    """
    ordered = sorted(panels, key=lambda panel: panel["left_cm"])
    views = {}
    for side in SIDES:
        shades = [(p["left_cm"], p["right_cm"]) for p in ordered if p["layer"] == side]
        visible, hidden = [], []
        for panel in ordered:
            width = panel["right_cm"] - panel["left_cm"]
            exposed = width
            if panel["layer"] != side:
                exposed -= covered_span(shades, panel["left_cm"], panel["right_cm"])
            (visible if exposed * 2 >= width else hidden).append(panel["flag_code"])
        views[side] = {"visible": visible, "hidden": hidden}
    return views
