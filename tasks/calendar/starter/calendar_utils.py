DAYS_PER_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def days_in_month(year, month):
    return DAYS_PER_MONTH[month - 1]


def month_name(month):
    return MONTH_NAMES[month]
