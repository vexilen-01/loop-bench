def parse_version(text):
    core, _, prerelease = text.partition("-")
    major, minor, patch = core.split(".")
    return major, minor, patch, tuple(prerelease.split(".")) if prerelease else (), ()


def compare_versions(left, right):
    return 0
