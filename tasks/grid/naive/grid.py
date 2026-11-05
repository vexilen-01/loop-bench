def make_grid(rows, columns, fill=0):
    return [[fill] * columns] * rows


def set_cell(grid, row, column, value):
    updated = list(grid[row])
    updated[column] = value
    grid[row] = updated
