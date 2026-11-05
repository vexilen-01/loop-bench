from bounded_queue import Recent


def test_keeps_only_the_last_capacity_values() -> None:
    recent = Recent(2)
    recent.push(1)
    recent.push(2)
    recent.push(3)

    assert recent.items() == [2, 3]


def test_capacity_one() -> None:
    recent = Recent(1)
    recent.push("a")
    recent.push("b")

    assert recent.items() == ["b"]


def test_empty_queue() -> None:
    assert Recent(2).items() == []
        
