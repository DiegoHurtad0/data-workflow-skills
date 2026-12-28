"""Synthetic preview only. No policy evaluation, logging or transfer."""


def assess(case):
    if (case.get("destination") != "approved" or case.get("audience") is not True
            or case.get("payload") != "synthetic" or case.get("attachments") is not False):
        return "hold"
    return "review_only"
