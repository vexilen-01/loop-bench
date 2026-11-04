def call_with_retries(func, attempts=3):
    last_error = None
    for _ in range(attempts):
        try:
            return func()
        except ValueError as exc:
            last_error = exc
    raise last_error
