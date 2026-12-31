"""Sellos de tiempo y comprobaciones basicas. Extracto literal de un modulo anterior del Grupo 7: solo lo que usa el codigo publicado."""

VERSION = "23.1.0-87ed9199d4"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def norm(value):
    return str(value or "").strip().casefold()


def stamp(time):
    end = time["Hour"] * 60 + time["Minute"]
    return (time["SimulationDays"], time["Month"], time["Day"], time["Dst"],
            end - time["Interval"], end, norm(time["DayType"]))
