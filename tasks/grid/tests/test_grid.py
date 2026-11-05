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


def test_two_grids_do_not_share_rows() -> None:
    first = make_grid(2, 2)
    second = make_grid(2, 2)
    set_cell(first, 0, 0, 9)

    assert second == [[0, 0], [0, 0]]
        
