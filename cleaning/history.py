from cleaning.transform import transform


def commit(d, op, preview):
    d.update(preview)
    d.operations = d.operations[: d.cursor] + [op]
    d.cursor += 1


def seek(d, position):
    if not 0 <= position <= len(d.operations):
        raise ValueError("Invalid history position.")
    frame = d.original
    for op in d.operations[:position]:
        frame = transform(frame, op, d.original)
    d.update(frame.copy(deep=False))
    d.cursor = position
