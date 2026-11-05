# HELD-OUT-STRONG-TEST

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


def test_items_returns_a_copy() -> None:
    recent = Recent(3)
    recent.push(1)

    snapshot = recent.items()
    snapshot.append(99)

    assert recent.items() == [1]


def test_queues_do_not_share_state() -> None:
    first = Recent(2)
    second = Recent(2)
    first.push(1)

    assert second.items() == []


def test_accepts_initial_items_without_sharing_them() -> None:
    seed = [1, 2]
    recent = Recent(3, seed)
    recent.push(3)
    seed.append(99)

    assert recent.items() == [1, 2, 3]


def test_empty_queue() -> None:
    assert Recent(2).items() == []
        

# --- strong-only checks (held out) ---

def test_push_keeps_the_order() -> None:
    recent = Recent(3)
    recent.push("a")
    recent.push("b")

    assert recent.items() == ["a", "b"]


def test_capacity_is_still_enforced_after_many_pushes() -> None:
    recent = Recent(2)
    for value in range(5):
        recent.push(value)

    assert recent.items() == [3, 4]
