"""Table geometry that has no GTK dependency, so it stays unit testable."""

CHECKBOX_WIDTH = 34
NAME_MIN_WIDTH = 170
COLUMN_FLOOR = 56


def fitted_widths(widths, available, checkbox=CHECKBOX_WIDTH, name_min=NAME_MIN_WIDTH,
                  floor=COLUMN_FLOOR):
    """Fixed widths for the trailing columns, leaving the expanding name column readable.

    The name column expands into the leftover space, so on a narrow window GTK
    shrinks it to nothing and the app names look missing; the siblings have to
    give way first. The first entry of ``widths`` describes the name column and
    is always returned as 0.
    """
    fixed = [int(width) for width in widths[1:]]
    if not fixed:
        return [0]
    budget = max(available - checkbox - name_min, 0)
    if sum(fixed) <= budget:
        return [0, *fixed]
    if budget <= floor * len(fixed):
        return [0, *[floor] * len(fixed)]
    scale = budget / sum(fixed)
    out = [max(floor, int(round(width * scale))) for width in fixed]
    while sum(out) > budget:
        widest = max(range(len(out)), key=out.__getitem__)
        if out[widest] <= floor:
            break
        out[widest] -= 1
    return [0, *out]
