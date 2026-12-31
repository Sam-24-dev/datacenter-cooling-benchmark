"""Entrada del contenedor de un ensayo C: verifica los binds, corre la etapa guard y, si pasa, el episodio."""
import hashlib
import json
import os
import signal
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

INPUT = Path('/lab/input')
WORK = Path('/lab/work')
ENGINE = Path('/lab/engine')
VENV = Path('/lab/venvs/probe')
PYTHON = (3, 10, 12)
EXPUESTO = ('/run/docker.sock', '/var/run/docker.sock', '/mnt/c', '/lab/private')


def require(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open('x', encoding='utf8') as report:
        json.dump(value, report, indent=2, allow_nan=False)


def etapa(prefijo, modo, limite):
    """Un proceso control_c.py en WORK/<prefijo>, con comando, salidas y codigo de salida guardados."""
    out = WORK / prefijo
    out.mkdir(mode=0o700)
    command = [str(VENV / 'bin/python'), '-I', '-B', str(INPUT / 'control_c.py'), modo]
    save(WORK / (prefijo + '.command.json'), command)
    with (WORK / (prefijo + '.stdout.log')).open('xb') as stdout, (WORK / (prefijo + '.stderr.log')).open('xb') as stderr:
        job = subprocess.run(['/usr/bin/timeout', '-k', '15s', limite, *command], cwd=out, stdin=subprocess.DEVNULL,
                             stdout=stdout, stderr=stderr, check=False)
    save(WORK / (prefijo + '.exit.json'), dict(exit_code=job.returncode))
    require(job.returncode == 0, f'{modo} exit {job.returncode}')
    return out


def main():
    os.umask(0o077)
    require((os.getuid(), os.getgid()) == (1000, 1000) and sys.version_info[:3] == PYTHON, 'interpreter')
    for p in (Path('/'), ENGINE, VENV, INPUT / 'control_c.py'):
        require(os.statvfs(p).f_flag & os.ST_RDONLY, 'mount mode ' + str(p))
    require(not any(Path(p).exists() for p in EXPUESTO), 'unexpected exposure')
    require(not any(WORK.iterdir()), 'fresh output required')
    signal.alarm(965)
    private = tempfile.mkdtemp(dir='/tmp', prefix='g7-c-')
    os.environ.update(HOME=private, TMPDIR=private, PIP_CONFIG_FILE='/dev/null')
    for name, expected in json.loads((INPUT / 'runtime-lock.json').read_bytes()).items():
        path = INPUT / name
        require(path.resolve(strict=True) == path and os.statvfs(path).f_flag & os.ST_RDONLY
                and digest(path) == expected, 'runtime bind integrity ' + name)
    recibo = json.loads((etapa('guard', 'guard', '60s') / 'guard.json').read_bytes())
    require(recibo['guard'] is True and recibo['physical'] is False and recibo['run_energyplus_llamado'] is False
            and recibo['estado_liberado'] is True, 'guard receipt')
    require(not any(WORK.rglob('eplusout*')), 'guard left engine outputs')
    out = etapa('s', 'episodio', '900s')
    result = json.loads((out / 'result.json').read_bytes())
    files = {}
    for f in sorted(WORK.rglob('*')):
        require(f.resolve(strict=True) == f and not f.is_symlink(), 'output link')
        if f.is_file():
            mode = f.stat()
            require(stat.S_IMODE(mode.st_mode) == 0o600 and mode.st_nlink == 1
                    and (mode.st_uid, mode.st_gid) == (1000, 1000), 'output permissions ' + f.name)
            files[str(f.relative_to(WORK))] = dict(sha256=digest(f), size=mode.st_size)
    save(WORK / 'outputs.json', files)
    print(json.dumps(dict(stage_ok=True, engine_exit=result['engine_exit'], pasos=result['pasos'],
                          outputs={'outputs.json': digest(WORK / 'outputs.json')})), flush=True)


if __name__ == '__main__':
    main()
