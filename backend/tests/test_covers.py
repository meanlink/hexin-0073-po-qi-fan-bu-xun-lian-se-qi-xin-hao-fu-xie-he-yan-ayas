from domain.covers import side_views


def panel(code, left, right, layer):
    return {"flag_code": code, "left_cm": left, "right_cm": right, "layer": layer}


def test_no_overlap_both_sides_read_all_from_marked_end():
    panels = [
        panel("FLAG-A", 0, 20, "front"),
        panel("FLAG-B", 30, 50, "back"),
        panel("FLAG-C", 60, 80, "front"),
    ]
    views = side_views(panels)
    assert views["front"] == {"visible": ["FLAG-A", "FLAG-B", "FLAG-C"], "hidden": []}
    assert views["back"] == {"visible": ["FLAG-A", "FLAG-B", "FLAG-C"], "hidden": []}


def test_far_flag_hidden_when_less_than_half_exposed():
    panels = [
        panel("FLAG-A", 0, 22, "front"),
        panel("FLAG-B", 10, 36, "back"),
    ]
    views = side_views(panels)
    # FLAG-B keeps 14 of 26 from the front; FLAG-A keeps 10 of 22 from the back
    assert views["front"] == {"visible": ["FLAG-A", "FLAG-B"], "hidden": []}
    assert views["back"] == {"visible": ["FLAG-B"], "hidden": ["FLAG-A"]}


def test_exactly_half_exposed_stays_visible():
    panels = [
        panel("FLAG-A", 0, 20, "front"),
        panel("FLAG-B", 10, 30, "back"),
    ]
    views = side_views(panels)
    assert views["front"]["visible"] == ["FLAG-A", "FLAG-B"]
    assert views["back"]["visible"] == ["FLAG-A", "FLAG-B"]


def test_coverage_unions_across_near_layer_flags():
    panels = [
        panel("FLAG-A", 0, 20, "front"),
        panel("FLAG-B", 10, 50, "back"),
        panel("FLAG-C", 40, 60, "front"),
    ]
    views = side_views(panels)
    # FLAG-B loses [10,20] and [40,50]: 20 of 40 covered, exactly half, still visible
    assert views["front"]["visible"] == ["FLAG-A", "FLAG-B", "FLAG-C"]
    panels[1]["right_cm"] = 52
    views = side_views(panels)
    # FLAG-B loses [10,20] and [40,52]: 22 of 42 covered, 20 < 21 exposed -> hidden
    assert views["front"] == {"visible": ["FLAG-A", "FLAG-C"], "hidden": ["FLAG-B"]}
    # from the back FLAG-C keeps 10 of 22 -> hidden, FLAG-A keeps exactly half -> visible
    assert views["back"] == {"visible": ["FLAG-A", "FLAG-B"], "hidden": ["FLAG-C"]}


def test_both_sides_keep_marked_end_order_not_mirror():
    panels = [
        panel("FLAG-A", 0, 10, "back"),
        panel("FLAG-B", 20, 30, "front"),
        panel("FLAG-C", 40, 50, "back"),
    ]
    views = side_views(panels)
    assert views["front"]["visible"] == ["FLAG-A", "FLAG-B", "FLAG-C"]
    assert views["back"]["visible"] == ["FLAG-A", "FLAG-B", "FLAG-C"]
