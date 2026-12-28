"""Routing for reviewed candidate IDs only. Nothing here grants access."""


def unique(items):
    if not isinstance(items, list) or not items:
        return False
    if not all(isinstance(x, str) and x and x.strip() == x and
               x.casefold() not in {"unknown", "?", "tbd", "pending", "desconocido", "n/a", "n/d", "sin definir"} for x in items):
        return False
    return len(set(items)) == 1


def assess(case):
    projects = case.get("projects")
    if not unique(projects) or projects[0].casefold() in {"playbook", "home", "unknown"}:
        return "clarify_project"
    if case.get("task") == "layout":
        return "inspect_layout"
    if case.get("task") != "ticket" or not unique(case.get("tickets")):
        return "clarify_ticket"
    return "inspect_ticket"
