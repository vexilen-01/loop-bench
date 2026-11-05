from matrix import identity, transpose


def test_transposes_a_square_matrix() -> None:
    assert transpose([[1, 2], [3, 4]]) == [[1, 3], [2, 4]]


def test_transposes_a_rectangular_matrix() -> None:
    assert transpose([[1, 2, 3], [4, 5, 6]]) == [[1, 4], [2, 5], [3, 6]]


def test_transposes_a_single_row() -> None:
    assert transpose([[1, 2, 3]]) == [[1], [2], [3]]


def test_transposing_twice_restores_the_input() -> None:
    rows = [[1, 2], [3, 4], [5, 6]]
    assert transpose(transpose(rows)) == rows


def test_identity_of_size_zero() -> None:
    assert identity(0) == []
        
