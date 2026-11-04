import math


def mean(values):
    return sum(values) / len(values)


def stdev(values):
    average = mean(values)
    variance = sum((value - average) ** 2 for value in values) / len(values)
    return math.sqrt(variance)
