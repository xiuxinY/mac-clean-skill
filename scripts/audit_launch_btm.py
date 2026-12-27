import os
from pathlib import Path
import plistlib
import re
import sys
import stat
from xml.parsers.expat import ExpatError
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HOME, children, emit, guard, run, status


def loaded():
    output = run('/bin/launchctl', 'list')
    return {row.split()[-1] for row in output.splitlines() if row.strip()} if output else None


def inspect(p, jobs):
    try:
        mode = p.lstat().st_mode
    except OSError:
        emit('unknown plist', str(p))
        return
    if not stat.S_ISREG(mode):
        emit('link or inaccessible', str(p))
        return
    if run('/usr/bin/plutil', '-lint', '--', str(p)) is None:
        emit('lint failed or inaccessible', str(p))
        return
    try:
        # Let macOS interpret legacy syntax, DOCTYPE and continued lines.
        xml = run('/usr/bin/plutil', '-convert', 'xml1', '-o', '-', '--', str(p))
        obj = plistlib.loads(xml.encode()) if xml else None
        if obj == {}:
            emit('empty placeholder, keep', str(p))
            return
        label = obj['Label']
        target = obj.get('Program') or obj.get('ProgramArguments', [None])[0]
        if not isinstance(label, str):
            raise ValueError
        state = 'loaded' if jobs and label in jobs else 'unseen in session' if jobs is not None else 'unknown'
        valid = isinstance(target, str) and target.startswith('/') and '\x00' not in target
        emit('E', str(p), label, state, target if valid else '-', status(target) if valid else 'unknown')
    except (ExpatError, ValueError, KeyError, TypeError, IndexError, plistlib.InvalidFileException):
        emit('unknown plist', str(p))


def btm(output):
    if not output:
        emit('BTM unknown')
        return
    count = 0
    for line in output.splitlines():
        m = re.match(r'^\s*(?:URL|Executable Path|Path):\s*(?:file://(?:localhost)?)?(/.*)$', line, re.I)
        if not m:
            continue
        path = unquote(m[1]) if 'file://' in line else m[1]
        if '\x00' in path:
            continue
        kind = 'Trash' if '/.Trash/' in path or '/.Trashes/' in path else (
            'volume' if path.startswith('/Volumes/') else 'application' if '/Applications/' in path else 'other')
        emit('BTM', kind, path, status(path))
        count += 1
    if not count:
        emit('BTM unknown format or empty')


def scan():
    jobs = loaded()
    for folder in [HOME / 'Library/LaunchAgents', Path('/Library/LaunchAgents'),
                   Path('/Library/LaunchDaemons'), Path('/System/Library/LaunchAgents'),
                   Path('/System/Library/LaunchDaemons')]:
        for p in children(folder):
            if p.suffix == '.plist':
                inspect(p, jobs)
            else:
                emit('unclassified file', str(p))
    for folder in [Path('/usr/local/bin'), HOME / '.local/bin']:
        for p in children(folder):
            try:
                if stat.S_ISLNK(p.lstat().st_mode):
                    target = os.readlink(p)
                    emit('link', str(p), target, status(p.parent / target))
            except OSError:
                emit('unknown link', str(p))
    btm(run('/usr/bin/sfltool', 'dumpbtm'))


if __name__ == '__main__':
    guard()
    scan()
