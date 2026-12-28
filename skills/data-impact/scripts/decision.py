"""Walk directed dependencies, distinguishing explicit leaves from missing nodes."""


def clean(key):
    return isinstance(key, str) and bool(key) and key.strip() == key and "," not in key


def assess(case):
    start, graph, readers = (case.get(k) for k in ("start", "graph", "readers"))
    if (not clean(start) or not isinstance(graph, dict) or not isinstance(readers, list) or not readers
            or not all(map(clean, readers)) or len(readers) != len(set(readers))):
        return "unknown:"
    active, visited, found = set(), set(), set()
    stack = [(start, False)]
    incomplete = False
    while stack:
        name, leaving = stack.pop()
        if leaving:
            active.remove(name)
            visited.add(name)
            continue
        if name in active:
            incomplete = True
            continue
        if name in visited:
            continue
        if name in readers:
            found.add(name)
        children = graph.get(name)
        if not isinstance(children, list) or (not children and name not in readers):
            incomplete = True
            continue
        active.add(name)
        stack.append((name, True))
        for child in children:
            if not clean(child):
                incomplete = True
                continue
            stack.append((child, False))
    scope = "unknown" if incomplete or not found else "integrated" if len(found) > 1 else "isolated"
    return scope + ":" + ",".join(sorted(found))
