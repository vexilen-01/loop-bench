import math


def round_half_away(value):
    if value >= 0:
        return math.floor(value + 0.5)
    return math.ceil(value - 0.5)
