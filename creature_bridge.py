"""One local Node worker per render process, using the studio's own cuboid rigs."""
import atexit, json, subprocess, threading
from pathlib import Path
_worker = None
_lock = threading.Lock()

@atexit.register
def close():
    if _worker is not None:
        _worker.stdin.close()
        _worker.wait()
        _worker.stdout.close()

def draw(d,f,fps,g):
    global _worker
    with _lock:
        if _worker is None or _worker.poll() is not None:
            try:
                _worker = subprocess.Popen(['node', str(Path(__file__).parent/'native'/'creatures.mjs')],
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            except FileNotFoundError as exc:
                raise ValueError('Install Node 22+ for the extended creature library') from exc
        _worker.stdin.write(json.dumps(dict(d=d,f=f,fps=fps,g=g),allow_nan=False)+'\n')
        _worker.stdin.flush()
        row=_worker.stdout.readline()
        if not row:raise ValueError('Creature worker exited unexpectedly')
        result=json.loads(row)
        if 'error' in result:raise ValueError(result['error'])
        return result['rows']
