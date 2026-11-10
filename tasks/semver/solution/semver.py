def _parse_core(core):
    parts = core.split(".")
    if len(parts) != 3:
        raise ValueError(f"invalid version core: {core!r}")
    numbers = []
    for part in parts:
        if not part.isascii() or not part.isdigit():
            raise ValueError(f"invalid version number: {part!r}")
        if len(part) > 1 and part[0] == "0":
            raise ValueError(f"leading zero in version number: {part!r}")
        numbers.append(int(part))
    return tuple(numbers)


def _valid_identifier(part):
    return bool(part) and all(
        char.isascii() and (char.isalnum() or char == "-") for char in part
    )


def _valid_prerelease_identifier(part):
    if not _valid_identifier(part):
        return False
    return not (part.isdigit() and len(part) > 1 and part[0] == "0")


def parse_version(text):
    core, has_build, build_text = text.partition("+")
    core, has_pre, pre_text = core.partition("-")
    major, minor, patch = _parse_core(core)
    prerelease = ()
    if has_pre:
        prerelease = tuple(pre_text.split("."))
        if not all(_valid_prerelease_identifier(part) for part in prerelease):
            raise ValueError(f"invalid prerelease: {text!r}")
    build = ()
    if has_build:
        build = tuple(build_text.split("."))
        if not all(_valid_identifier(part) for part in build):
            raise ValueError(f"invalid build metadata: {text!r}")
    return major, minor, patch, prerelease, build


def _compare_prerelease(left, right):
    if not left and not right:
        return 0
    if not left:
        return 1
    if not right:
        return -1
    for a, b in zip(left, right):
        if a == b:
            continue
        if a.isdigit() and b.isdigit():
            a_value, b_value = int(a), int(b)
            return (a_value > b_value) - (a_value < b_value)
        return (a > b) - (a < b)
    return (len(left) > len(right)) - (len(left) < len(right))


def compare_versions(left, right):
    a = parse_version(left)
    b = parse_version(right)
    for index in range(3):
        if a[index] != b[index]:
            return (a[index] > b[index]) - (a[index] < b[index])
    return _compare_prerelease(a[3], b[3])
