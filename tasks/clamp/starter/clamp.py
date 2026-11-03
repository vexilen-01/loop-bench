def clamp(value, low, high):
    if low > high:
        raise ValueError("low must not exceed high")
    return min(low, max(value, high))
