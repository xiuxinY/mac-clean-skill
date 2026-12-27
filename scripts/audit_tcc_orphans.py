import os
import stat
from contextlib import contextmanager
from pathlib import Path
import plistlib
import re
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HOME, emit, guard, run
from audit_launch_btm import loaded


def rows(db):
    if sqlite3.sqlite_version_info < (3, 22, 0):
        raise ValueError
    def snapshot():
        with directory(db.parent) as parent:
            info = os.stat(db.name, dir_fd=parent, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError
        for suffix in ('-wal', '-journal', '-shm'):
            try:
                os.lstat(str(db) + suffix)
            except FileNotFoundError:
                continue
            raise ValueError
        s = db.stat()
        return s.st_ino, s.st_size, s.st_mtime_ns
    before = snapshot()
    conn = sqlite3.connect(db.as_uri() + '?mode=ro&immutable=1', uri=True)
    try:
        conn.execute('PRAGMA query_only=ON')
        conn.execute('PRAGMA trusted_schema=OFF')
        result = conn.execute('SELECT service, client, client_type, auth_value FROM access').fetchall()
    finally:
        conn.close()
    if before != snapshot():
        raise ValueError
    return result


DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


@contextmanager
def directory(path):
    if path.anchor != '/' or '..' in path.parts:
        raise ValueError
    fd = os.open('/', DIR_FLAGS)
    try:
        for name in path.parts[1:]:
            child = os.open(name, DIR_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def identifier(app):
    contents = os.open('Contents', DIR_FLAGS, dir_fd=app)
    try:
        info = os.stat('Info.plist', dir_fd=contents, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode) or info.st_size > 4194304:
            return None
        fd = os.open('Info.plist', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=contents)
        with os.fdopen(fd, 'rb') as f:
            if not os.path.samestat(info, os.fstat(fd)):
                return None
            data = f.read(4194305)
            if len(data) <= 4194304:
                return plistlib.loads(data).get('CFBundleIdentifier')
    finally:
        os.close(contents)


def bundles(roots):
    found = set()

    def visit(fd, name, depth):
        if name.lower().endswith('.app'):
            try:
                value = identifier(fd)
                if isinstance(value, str):
                    found.add(value)
            except Exception:
                emit('unknown bundle metadata')
        if depth >= 32:
            emit('unknown deep subtree')
            return
        for part in os.listdir(fd):
            try:
                mode = os.stat(part, dir_fd=fd, follow_symlinks=False).st_mode
                if not stat.S_ISDIR(mode):
                    continue
                child = os.open(part, DIR_FLAGS, dir_fd=fd)
                try:
                    visit(child, part, depth + 1)
                finally:
                    os.close(child)
            except OSError:
                emit('unknown bundle subtree')

    for root in roots:
        try:
            with directory(root) as fd:
                visit(fd, root.name, 0)
        except (OSError, ValueError):
            emit('unknown app root', str(root))
    return found


def path_evidence(client):
    path = Path(client)
    try:
        with directory(path.parent) as parent:
            mode = os.stat(path.name, dir_fd=parent, follow_symlinks=False).st_mode
            if not stat.S_ISLNK(mode):
                return 'path present, verify'
    except (ValueError, OSError):
        pass
    return 'path unknown, verify'


def evidence(client, kind, ids, jobs):
    if kind == 1 and client.startswith('/') and '\x00' not in client:
        return path_evidence(client)
    if kind != 0 or not re.fullmatch(r'[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+', client):
        return 'unknown, verify'
    if client in ids or (jobs and client in jobs):
        return 'bundle or launch evidence, keep'
    matches = run('/usr/bin/mdfind', 'kMDItemCFBundleIdentifier == "' + client + '"')
    return 'indexed, keep' if matches else 'unknown, unconfirmed, verify'


def scan():
    jobs = loaded()
    ids = None
    for scope, root in [('user', HOME), ('system', Path('/'))]:
        try:
            entries = rows(root / 'Library/Application Support/com.apple.TCC/TCC.db')
        except (OSError, ValueError, sqlite3.Error):
            emit(scope, 'unknown: inaccessible, changing, sidecars or schema')
            continue
        if entries and ids is None:
            roots = [Path('/Applications'), Path('/System/Applications'), HOME / 'Applications']
            roots.append(HOME / '.local/share/applications')
            ids = bundles(roots)
        for value, title in [(2, 'Allowed'), (0, 'Denied'), (None, 'Other')]:
            for service, client, kind, auth in entries:
                if (auth if auth in (0, 2) else None) == value and isinstance(client, str):
                    emit(scope, title, str(service), client, kind if isinstance(kind, int) else '?',
                         evidence(client, kind, ids, jobs))


if __name__ == '__main__':
    guard()
    scan()
