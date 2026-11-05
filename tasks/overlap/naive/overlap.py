def overlaps(a_start, a_end, b_start, b_end):
    if a_start == a_end:
        return a_start in (b_start, b_end)
    if b_start == b_end:
        return b_start in (a_start, a_end)
    return a_start < b_end and b_start < a_end
