"""Local, bounded command output. Never echo subprocess errors."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

HOME = Path.home()


def guard():
    if sys.platform != 'darwin' or os.geteuid() == 0:
        sys.exit('Requires a non-root macOS session')


def run(*args):
    try:
        return subprocess.check_output(args, stderr=subprocess.DEVNULL,
                                       timeout=45).decode()
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return None


def emit(*fields):
    def mask(value):
        if not isinstance(value, str):
            return value
        decoded = value
        for _ in range(5):
            next_value = unquote(decoded)
            if decoded == next_value:
                break
            decoded = next_value
        else:
            return '<encoded private value>'
        masked = re.sub(re.escape(str(HOME)) + r'(?=/|$)', '~', decoded, flags=re.I)
        masked = re.sub(r'(/(?:Users|Volumes|home)/+)[^/]+', r'\1<private>', masked, flags=re.I)
        return masked if masked != decoded else value
    print(json.dumps([mask(x) for x in fields], ensure_ascii=True))


def status(path):
    try:
        Path(path).stat()
        return 'present'
    except FileNotFoundError:
        return 'unknown' if str(path).startswith('/Volumes/') else 'missing'
    except OSError:
        return 'unknown'


def children(path):
    try:
        return list(path.iterdir())
    except OSError:
        emit('unknown', str(path))
        return []
