from cleaning.transform import transform


def repair(project, dataset, old, new):
    """Rewrite references only, preserving labels, literal values and history."""

    def update(spec):
        for key in ("x", "y", "color", "size", "column"):
            if spec.get(key) == old:
                spec[key] = new
        if "columns" in spec:
            spec["columns"] = [new if col == old else col for col in spec["columns"]]
        for condition in spec.get("filters", []):
            update(condition)
        for widget in spec.get("widgets", []):
            update(widget)
        if "config" in spec:
            update(spec["config"])

    for spec in [*project.charts.values(), *project.dashboards.values()]:
        if spec.get("dataset") == dataset.id:
            update(spec)
    update(project.analysis.get(dataset.id, {}))
    for view in project.settings.get("views", {}).get(dataset.id, {}).values():
        update(view)
        if view.get("sort") == old:
            view["sort"] = new


def rename_steps(d, position):
    steps = []
    for op in d.operations[:position]:
        if op["action"] == "Restore original":
            steps.clear()
        elif op["action"] == "Rename":
            steps.append((op["column"], op["name"]))
    return steps


def update_links(p, d, previous):
    current = rename_steps(d, d.cursor)
    if p is None or previous == current:
        return
    for old, new in reversed(previous):
        repair(p, d, new, old)
    for old, new in current:
        repair(p, d, old, new)


def commit(d, op, preview, project=None):
    previous = rename_steps(d, d.cursor)
    d.update(preview)
    d.operations = d.operations[: d.cursor] + [op]
    d.cursor += 1
    update_links(project, d, previous)


def seek(d, position, project=None):
    if not 0 <= position <= len(d.operations):
        raise ValueError("Invalid history position.")
    previous = rename_steps(d, d.cursor)
    frame = d.original
    for op in d.operations[:position]:
        frame = transform(frame, op, d.original)
    d.update(frame.copy(deep=False))
    d.cursor = position
    update_links(project, d, previous)
