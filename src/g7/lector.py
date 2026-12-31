"""mixed.stream de R1 para varios dias: mismas comprobaciones, con el calendario del RunPeriod (y su Dst)
en vez de 1 de enero sin horario de verano."""
import math
import re

from mixed import VERSION, norm, require


def stream(path, dictionary, calendario, ubicacion):
    """ESO/MTR -> {(indice, sello redondeado): (valor, sello)}. calendario = [(mes, dia, tipo_dia, dst)] por dia simulado.
    ubicacion = (latitud, longitud, huso, elevacion) que el motor debe declarar."""
    lines = path.read_text().splitlines()
    require(VERSION in lines[0] and lines[-2] == "End of Data", "stream framing")
    trailer = re.fullmatch(r"Number of Records Written=\s*(\d+)\s*", lines[-1].strip())
    require(trailer, "stream record trailer")
    boundary = lines.index("End of Data Dictionary")
    declared = {}
    for line in lines[1:boundary]:
        data, _, note = line.partition("!")
        parts = [v.strip() for v in data.split(",")]
        index = int(parts[0])
        if index <= 6:
            require(index in range(1, 7), "unknown stream stamp dictionary")
            continue
        require(index not in declared and len(parts) in (3, 4), "stream dictionary duplicate/shape")
        match = re.fullmatch(r"(.*?)\s*\[([^]]*)\]", parts[-1])
        require(match, "stream units")
        frequency = note.strip().casefold()
        if frequency.startswith("timestep"):
            frequency = "zone timestep"
        elif frequency.startswith("each call") or frequency.startswith("detailed"):
            frequency = "hvac system timestep"
        elif frequency.startswith("daily"):
            frequency = "daily"
        else:
            raise ValueError("unknown stream frequency")
        declared[index] = (norm(match[1]), norm(parts[2]) if len(parts) == 4 else "",
                           norm(match[2]), frequency, int(parts[1]))
    expected = {d["ReportDataDictionaryIndex"]:
                (norm(d["Name"]), norm(d["KeyValue"]), norm(d["Units"]),
                 norm(d["ReportingFrequency"]), 7 if norm(d["ReportingFrequency"]) == "daily" else 1)
                for d in dictionary}
    require(declared == expected, "stream dictionary scope/identity/units " + path.suffix)

    def fecha(parts):
        """(dia simulado, mes, dia, dst) y el tipo de dia, contra el calendario."""
        simday, month, day, dst = map(int, parts[1:5])
        require(1 <= simday <= len(calendario)
                and (month, day, norm(parts[-1]), dst) == calendario[simday - 1], "stream timestamp bounds")
        return simday, month, day, dst

    current = None
    daily = False
    environment = False
    stamp_used = True
    today = 1
    result = {}
    numeric_count = 0
    for line in lines[boundary + 1:-2]:
        parts = [v.strip() for v in line.split(",")]
        index = int(parts[0])
        if index == 1:
            require(not environment and len(parts) == 6 and norm(parts[1]) == "run period 1"
                    and tuple(map(float, parts[2:])) == ubicacion, "stream environment")
            environment = True
        elif index == 2:
            require(stamp_used, "unused stream timestamp")
            stamp_used = False
            require(environment and len(parts) == 9, "stream timestamp")
            head = fecha(parts)
            # tras la linea diaria toca el dia siguiente; sin ella (ESO sin series diarias) puede cambiar solo
            require(head[0] in ((today + 1,) if daily else (today, today + 1)), "stream day order")
            today, daily = head[0], False
            hour = int(parts[5])
            start, end = map(float, parts[6:8])
            require(1 <= hour <= 24 and 0 <= start < end <= 60, "stream timestamp bounds")
            current = (*head, (hour - 1) * 60 + start, (hour - 1) * 60 + end, norm(parts[8]))
        elif index == 3:
            require(stamp_used, "unused stream timestamp")
            stamp_used = False
            require(environment and not daily and len(parts) == 6, "stream daily stamp")
            head = fecha(parts)
            require(head[0] == today, "stream day order")
            current = (*head, 0, 1440, norm(parts[5]))
            daily = True
        else:
            require(index in declared and current is not None, "unknown stream row")
            name, key, unit, frequency, count = declared[index]
            require(len(parts) == count + 1 and daily == (frequency == "daily"), "stream data shape/frequency")
            values = tuple(map(float, parts[1:]))
            require(all(math.isfinite(x) for x in values), "stream nonfinite")
            # SQLite redondea los minutos; el tiempo real del stream se conserva aparte
            rounded = (*current[:4], math.floor(current[4] + 0.5), math.floor(current[5] + 0.5), current[6])
            token = (index, rounded)
            require(token not in result, "duplicate stream value")
            result[token] = (values[0], current)
            stamp_used = True
            numeric_count += 1
    require(stamp_used and numeric_count == int(trailer[1]) and today == len(calendario), "stream count")
    return result
