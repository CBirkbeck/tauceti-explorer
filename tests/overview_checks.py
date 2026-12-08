"""What the browser suite (tests/validate_browser.py) asks of the overview, as plain functions of what it measures on
the page, so that the unit tests (tests/test_overview_checks.py) can hold them to the cases they exist for."""
from __future__ import annotations


def light(visible: dict, rendered: int, drawn: dict) -> bool:
    """Whether the overview is light: nothing below a roadmap is drawn. It resolves no roadmap and draws no layer or
    planet; each roadmap in view is one group, an unresolved point, and each name shown one more; no name is a layer's,
    a planet's, or one of theirs.

    `visible` and `rendered` are the graph's own account (TauExplorer.graph.debugState()); `drawn` is what the chart
    holds: `points`, the roadmaps drawn as points; `groups`, every group in the roadmaps' layer; `labels`, every group
    in the names' layer; `deep`, the names of layers, planets and what hangs from them. The count is the data's: the
    fixed budget this replaced (600 groups, set on 2026-09-15 for a map of 212 roadmaps) failed every run from
    2026-11-07, since every roadmap in view is a point and the atlas held 1,439 roadmaps on 2026-12-08."""
    return (visible["resolved"] == 0 and visible["stars"] == 0 and visible["planets"] == 0
            and drawn["groups"] == drawn["points"] == visible["constellations"]
            and rendered == drawn["points"] + drawn["labels"] and drawn["deep"] == 0)
