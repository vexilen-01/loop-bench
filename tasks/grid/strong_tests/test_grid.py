# HELD-OUT-STRONG-TEST

from grid import make_grid, set_cell


def test_grid_has_the_requested_shape() -> None:
    grid = make_grid(2, 3)

    assert len(grid) == 2
    assert all(len(row) == 3 for row in grid)


def test_grid_is_filled() -> None:
    assert make_grid(2, 2, 7) == [[7, 7], [7, 7]]


def test_setting_a_cell_updates_only_that_cell() -> None:
    grid = make_grid(3, 3, 0)
    set_cell(grid, 0, 0, 7)

    assert grid == [[7, 0, 0], [0, 0, 0], [0, 0, 0]]


def test_setting_a_cell_in_the_last_row() -> None:
    grid = make_grid(2, 2, 0)
    set_cell(grid, 1, 1, 5)

    assert grid == [[0, 0], [0, 5]]


def test_rows_are_not_the_same_object() -> None:
    grid = make_grid(3, 1)

    assert grid[0] is not grid[1]
    assert grid[1] is not grid[2]


def test_two_grids_do_not_share_rows() -> None:
    first = make_grid(2, 2)
    second = make_grid(2, 2)
    set_cell(first, 0, 0, 9)

    assert second == [[0, 0], [0, 0]]
        

# --- strong-only checks (held out) ---

def test_setting_one_row_leaves_the_other_rows_alone() -> None:
    grid = make_grid(2, 3)
    set_cell(grid, 0, 1, 9)

    assert grid[1] == [0, 0, 0]


def test_fill_value_is_repeated_per_cell() -> None:
    grid = make_grid(3, 2, "x")

    assert grid == [["x", "x"], ["x", "x"], ["x", "x"]]
