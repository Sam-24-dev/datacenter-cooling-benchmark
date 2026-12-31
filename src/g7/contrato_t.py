"""Contrato SQLite para Timestep T y varios dias. validator.py no se edita: se sustituyen dos reglas."""
import validator as v

HVAC = 'HVAC System Timestep'


def cobertura(sql, T, dias=1):
    """24*T pasos de zona completos por dia en cada serie y 1440 min contiguos por dia en cada serie HVAC."""
    v.require(60 % T == 0, f'paso de zona sin minutos enteros {T}')
    paso = 60 // T
    zona = v.query(sql, 'select t.TimeIndex,t.SimulationDays,t.Hour*60+t.Minute,t.Interval from Time t '
                        'join EnvironmentPeriods e using(EnvironmentPeriodIndex) where e.EnvironmentType=3 '
                        'and t.WarmupFlag=0 and t.TimeIndex in (select r.TimeIndex from ReportData r '
                        'join ReportDataDictionary d using(ReportDataDictionaryIndex) '
                        "where d.ReportingFrequency='Zone Timestep') order by 2,3")
    v.require([tuple(r[1:]) for r in zona]
              == [(d, paso * i, paso) for d in range(1, dias + 1) for i in range(1, 24 * T + 1)],
              f'zone rows {len(zona)}')
    wanted = sorted(r[0] for r in zona)
    series = {}
    for code, frequency, index, day, end, dur in v.query(sql, (
            'select d.ReportDataDictionaryIndex,d.ReportingFrequency,r.TimeIndex,t.SimulationDays,'
            't.Hour*60+t.Minute,t.Interval from ReportDataDictionary d left join ReportData r '
            'using(ReportDataDictionaryIndex) left join Time t using(TimeIndex)')):
        series.setdefault((code, frequency), []).append((index, day, end, dur))
    v.require(any(f == 'Zone Timestep' for _, f in series), 'no zone series')
    for (code, frequency), rows in series.items():
        v.require(all(r[0] is not None and r[2] is not None for r in rows), f'empty series {code}')
        if frequency == 'Zone Timestep':
            v.require(sorted(r[0] for r in rows) == wanted, f'incomplete zone series {code}')
        elif frequency == HVAC:
            cursor = dict.fromkeys(range(1, dias + 1), 0)
            for _, day, end, dur in sorted(rows, key=lambda r: (r[1], r[2])):
                # SQLite redondea a minutos enteros; la contiguidad exacta se comprueba contra el ESO
                v.require(day in cursor and abs(end - dur - cursor[day]) <= 1, f'HVAC gap or overlap {code}')
                cursor[day] = end
            v.require(set(cursor.values()) == {1440}, f'HVAC coverage {code} {cursor}')
        else:
            v.require(frequency == 'Daily' and len(rows) == dias, f'unexpected series {code} {frequency}')


def evaluate(case, T, dias=1, n_api=8):
    """T=1 y un dia: el contrato original. Si no, intervals y reconciliations sustituidos solo durante esta llamada."""
    if T == 1 and dias == 1:
        return v.evaluate(case)

    def intervals(case):
        sql = case['out'] / 'eplusout.sql'
        v.require(v.query(sql, 'select NumTimestepsPerHour from Simulations') == [(T,)], 'timesteps per hour')
        cobertura(sql, T, dias)

    def reconciliations(case):
        r, sql = case['receipt'], case['out'] / 'eplusout.sql'
        join = 'from ReportData join ReportDataDictionary d using(ReportDataDictionaryIndex) '
        eso, = v.query(sql, 'select count(*) ' + join + "where d.ReportingFrequency!='Daily'")[0]
        mtr, = v.query(sql, 'select count(*) ' + join + 'where d.IsMeter=1')[0]
        v.require(r.get('scientific_validation_pass') is True, 'receipt not passing')
        v.require(r.get('sql') == v.digest(sql), 'receipt is for another SQL')
        v.require((r.get('API_SQL'), r.get('readbacks_SQL')) == (n_api * 24 * T * dias, 288 * T * dias),
                  'API-SQL or readback counts')
        v.require(r.get('crosschecks') == {'eso': eso, 'mtr': mtr}, f'SQL has eso={eso} mtr={mtr}')
        v.require(r.get('outputs'), 'receipt lists no outputs')
        for name, sha in r['outputs'].items():
            v.require(v.digest(case['receipt_dir'] / name) == sha, 'receipt output ' + name)

    original = v.CHECKS
    cambios = {v.intervals: intervals, v.reconciliations: reconciliations}
    v.CHECKS = tuple(cambios.get(check, check) for check in original)
    try:
        return v.evaluate(case)
    finally:
        v.CHECKS = original
