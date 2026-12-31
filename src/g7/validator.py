"""SQLite acceptance contract (CONTRATO_SQLITE.md). Read-only; verdict ACCEPT, REVIEW or REJECT."""
import hashlib
import re
import sqlite3

VERSION = '23.1.0-87ed9199d4'
IMAGE = 'sha256:490213595fa37a14a2a29912e50f4ac94a35c8924f6713f03756546c55d59a5b'
LIBRARY = 'a8d673fc2a20f1aee9151556255639f9b68c1dc489d954e6d74bfff045c1bc40'
SUMMARY = r'EnergyPlus Completed Successfully--\s*(\d+) Warning;\s*(\d+) Severe Errors'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def query(path, statement):
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
    try:
        return db.execute(statement).fetchall()
    finally:
        db.close()


def flags(sql):
    rows = query(sql, 'select Completed,CompletedSuccessfully from Simulations')
    require(len(rows) == 1, 'Simulations rows')
    return tuple({'1': 'TRUE', '0': 'FALSE'}.get(str(x), str(x).upper()) for x in rows[0])


def engine_identity(case):
    out = case['out']
    require(case['identity'].get('image') == IMAGE, 'container image')
    require(case['identity'].get('library_sha256') == LIBRARY, 'engine library')
    version, = query(out / 'eplusout.sql', 'select EnergyPlusVersion from Simulations')[0]
    require(VERSION in version, 'SQL engine version')
    require(VERSION in (out / 'eplusout.err').read_text().splitlines()[0], 'ERR engine version')


def exits(case):
    values = {k: case['exits'].get(k) for k in ('engine', 'adapter', 'container')}
    require(all(type(v) is int and v == 0 for v in values.values()), f'exit codes {values}')


def end_err(case):
    end = re.match(SUMMARY, (case['out'] / 'eplusout.end').read_text().strip())
    require(end, 'END without success line')
    err = re.search(SUMMARY, (case['out'] / 'eplusout.err').read_text().strip().splitlines()[-1])
    require(err and err.groups() == end.groups(), 'END and ERR disagree')


def severe_fatal(case):
    text = (case['out'] / 'eplusout.err').read_text()
    bad = len(re.findall(r'\*\*\s*(?:Severe|Fatal)\s*\*\*', text, re.I))
    end = re.match(SUMMARY, (case['out'] / 'eplusout.end').read_text().strip())
    require(bad == 0 and end and end[2] == '0', f'{bad} Severe/Fatal lines or END count not zero')


def sql_integrity(case):
    sql = case['out'] / 'eplusout.sql'
    before = digest(sql)
    require(not list(case['out'].glob('eplusout.sql-*')), 'open journal')
    for pragma, good in (('integrity_check', [('ok',)]), ('quick_check', [('ok',)]), ('foreign_key_check', [])):
        require(query(sql, 'pragma ' + pragma) == good, pragma)
    require(digest(sql) == before, 'SQL changed while reading')


def fingerprints(case):
    for name in ('eplusout.sql', 'eplusout.end', 'eplusout.err'):
        require(digest(case['out'] / name) == case['expected'].get(name), 'hash ' + name)


def intervals(case):
    """24 hourly weather intervals. shortcut: assumes Timestep=1; rewrite if Timestep changes."""
    sql = case['out'] / 'eplusout.sql'
    require(query(sql, 'select NumTimestepsPerHour from Simulations') == [(1,)], 'timesteps per hour')
    zone = query(sql, 'select t.TimeIndex,t.Hour from Time t join EnvironmentPeriods e '
                      'using(EnvironmentPeriodIndex) where e.EnvironmentType=3 and t.Interval=60 '
                      'and t.WarmupFlag=0 order by t.Hour')
    require([h for _, h in zone] == list(range(1, 25)), f'hourly rows {len(zone)}')
    wanted = sorted(i for i, _ in zone)
    codes = query(sql, 'select ReportDataDictionaryIndex from ReportDataDictionary '
                       "where ReportingFrequency='Zone Timestep'")
    require(codes, 'no zone series')
    seen = {}
    for code, index in query(sql, 'select ReportDataDictionaryIndex,TimeIndex from ReportData'):
        seen.setdefault(code, []).append(index)
    require(all(sorted(seen.get(c, [])) == wanted for c, in codes), 'incomplete zone series')


def reconciliations(case):
    """Binds the already accepted reconciliation receipt to this SQL; does not redo it."""
    r, sql = case['receipt'], case['out'] / 'eplusout.sql'
    join = 'from ReportData join ReportDataDictionary d using(ReportDataDictionaryIndex) '
    eso, = query(sql, 'select count(*) ' + join + "where d.ReportingFrequency!='Daily'")[0]
    mtr, = query(sql, 'select count(*) ' + join + 'where d.IsMeter=1')[0]
    require(r.get('scientific_validation_pass') is True, 'receipt not passing')
    require(r.get('sql') == digest(sql), 'receipt is for another SQL')
    require((r.get('API_SQL'), r.get('readbacks_SQL')) == (192, 288), 'API-SQL or readback counts')
    require(r.get('crosschecks') == {'eso': eso, 'mtr': mtr}, f'SQL has eso={eso} mtr={mtr}')
    require(r.get('outputs'), 'receipt lists no outputs')
    for name, sha in r['outputs'].items():
        require(digest(case['receipt_dir'] / name) == sha, 'receipt output ' + name)


CHECKS = (engine_identity, exits, end_err, severe_fatal, sql_integrity, fingerprints, intervals, reconciliations)


def evaluate(case):
    failed = {}
    for check in CHECKS:
        try:
            check(case)
        except (ValueError, KeyError, IndexError, OSError, sqlite3.Error) as error:
            failed[check.__name__] = f'{type(error).__name__}: {error}'
    pair = None
    try:
        pair = flags(case['out'] / 'eplusout.sql')
        require(pair in (('FALSE', 'FALSE'), ('TRUE', 'TRUE')), f'flags {pair}')
    except (ValueError, sqlite3.Error) as error:
        failed['flags'] = f'{type(error).__name__}: {error}'
    verdict = 'REJECT' if failed else 'REVIEW' if pair == ('TRUE', 'TRUE') else 'ACCEPT'
    return dict(verdict=verdict, flags=pair, failed=failed)
