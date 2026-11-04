def call_with_retries(func, attempts=3):
    for _ in range(attempts - 1):
        try:
            return func()
        except ValueError:
            continue
