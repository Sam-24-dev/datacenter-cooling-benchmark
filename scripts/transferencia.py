"""Recalcula el contraste descriptivo de caudal a partir de agregados o de los SQL originales."""
import argparse
import csv
import math
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "results/2026-12-29/transferencia.csv"
CASES = (("Singapur", "C1", 400), ("Singapur", "T2", 300),
         ("Guayaquil", "T1", 400), ("Guayaquil", "T3", 300))
COLUMNS = ("clima", "piloto", "caudal_kg_s", "intervalos", "seis_GJ", "ventilador_torre_GJ")


def energy(path):
    """Lee un SQL cerrado y completo de un piloto conocido de 72 h con 4 pasos/h."""
    with sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        by_type = {}
        for key, name, unit in db.execute(
            "SELECT ReportDataDictionaryIndex, Name, Units FROM ReportDataDictionary "
            "WHERE ReportingFrequency='Zone Timestep' AND IsMeter=0"
        ):
            if unit == "J":
                by_type.setdefault(name, []).append(key)
        totals = []
        times = None
        for name, count in (("Chiller", 1), ("Fan", 1), ("Pump", 3), ("Cooling Tower Fan", 1)):
            keys = by_type.get(name + " Electricity Energy", [])
            if len(keys) != count:
                raise ValueError(f"{name}: se esperaban {count} series")
            for key in keys:
                pairs = list(db.execute(
                    "SELECT r.TimeIndex, r.Value FROM ReportData r JOIN Time t USING (TimeIndex) "
                    "WHERE r.ReportDataDictionaryIndex=? AND t.WarmupFlag=0 AND t.Interval=15 "
                    "ORDER BY r.TimeIndex", (key,)))
                ticks = [i for i, _ in pairs]
                if len(ticks) != 288 or len(set(ticks)) != 288 or (times is not None and times != ticks):
                    raise ValueError("Se requieren 288 intervalos únicos y alineados")
                times = ticks
                values = [x for _, x in pairs[96:]]
                if not all(math.isfinite(x) and x >= 0 for x in values):
                    raise ValueError("Energía fuera de rango")
                totals.append(math.fsum(values) / 1e9)
    return math.fsum(totals), totals[-1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sql", type=Path, nargs=4, metavar=("C1", "T2", "T1", "T3"),
                    help="SQL locales cerrados, en ese orden. Conserva los originales.")
    args = ap.parse_args()
    with TABLE.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
    if tuple(reader.fieldnames or []) != COLUMNS or len(rows) != len(CASES):
        raise ValueError("Tabla incompatible")
    results = []
    for i, (row, (climate, case, flow)) in enumerate(zip(rows, CASES)):
        if (row["clima"], row["piloto"], int(row["caudal_kg_s"]), int(row["intervalos"])) != (climate, case, flow, 192):
            raise ValueError(f"Metadatos incompatibles en {case}")
        total, fan = float(row["seis_GJ"]), float(row["ventilador_torre_GJ"])
        if not math.isfinite(total) or not 0 < fan < total:
            raise ValueError(f"Energía incoherente en {case}")
        if args.sql:
            actual = energy(args.sql[i])
            if any(abs(x - y) > 5.1e-10 for x, y in zip((total, fan), actual)):
                raise ValueError(f"Los agregados del SQL no coinciden en {case}")
        results.append((total, total - fan))
        if i % 2:
            six, five = (100 * (y / x - 1) for x, y in zip(results[i-1], results[i]))
            print(f"{climate}: seis componentes {six:+.3f} %, sin ventilador de torre {five:+.3f} %")


if __name__ == "__main__":
    main()
