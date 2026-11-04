def transpose(rows):
    return [list(row) for row in zip(*rows[::-1])]


def identity(size):
    return [[1 if row == column + 1 else 0 for column in range(size)] for row in range(size)]
