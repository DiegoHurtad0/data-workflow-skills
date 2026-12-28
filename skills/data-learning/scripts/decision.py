"""Count scoped mechanisms and unique occurrences. Never persist or adopt a rule."""


def assess(case):
    events = case.get("events")
    if not events or any(not isinstance(row, list) or len(row) != 5 or not all(
            isinstance(x, str) and x.strip() and x == x.strip() for x in row) for row in events):
        return "verify_identity"
    if type(case.get("exposures")) is not int or case["exposures"] <= 0:
        return "insufficient_exposure"
    incidents = {tuple(row) for row in events}
    mechanisms = {key[:4] for key in incidents}
    return f"lessons:{len(mechanisms)}/incidents:{len(incidents)}"
