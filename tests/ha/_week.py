DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def hm(h: int, m: int = 0) -> dict:
    return {"hours": h, "minutes": m, "seconds": 0}


def week(*hours_per_day: tuple[int, int]) -> dict:
    padded = [*hours_per_day, *[(0, 0)] * (7 - len(hours_per_day))]
    return {day: hm(*value) for day, value in zip(DAYS, padded, strict=True)}


FOUR_DAYS = week((8, 45), (8, 45), (8, 45), (8, 45))
FOUR_DAY_MINUTES = [525, 525, 525, 525, 0, 0, 0]
