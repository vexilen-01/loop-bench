def make_grid(rows, columns, fill=0):
    return [[fill] * columns] * rows


def set_cell(grid, row, column, value):
    grid[row][column] = value
