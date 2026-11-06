def parse_version(text):
    core, has_build, build_text = text.partition("+")
    core, has_pre, pre_text = core.partition("-")
    major, minor, patch = (int(part) for part in core.split("."))
    prerelease = tuple(pre_text.split(".")) if has_pre else ()
    build = tuple(build_text.split(".")) if has_build else ()
    return major, minor, patch, prerelease, build


def compare_versions(left, right):
    a = parse_version(left)
    b = parse_version(right)
    for index in range(3):
        if a[index] != b[index]:
            return -1 if a[index] < b[index] else 1
    if a[3] == b[3]:
        return 0
    if not a[3]:
        return 1
    if not b[3]:
        return -1
    return -1 if a[3] < b[3] else 1
