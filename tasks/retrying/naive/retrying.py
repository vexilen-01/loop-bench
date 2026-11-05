def call_with_retries(func, attempts=3):
    for _ in range(attempts):
        try:
            return func()
        except ValueError:
            continue
