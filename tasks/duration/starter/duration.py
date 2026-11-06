def format_duration(seconds):
    hours = seconds // 3600
    minutes = seconds // 60
    remainder = seconds % 60
    return f"{hours}h {minutes}m {remainder}s"
