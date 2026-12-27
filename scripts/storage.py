import argparse
import os
from pathlib import Path
import shutil
import stat
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import HOME, children, emit, guard, run

CACHE = """ .cache/uv .npm/_cacache .npm/_npx Library/pnpm/store
.local/share/pnpm/store .bun/install/cache Library/Caches/pip .cache/pip
Library/Caches/Homebrew Library/Logs/Homebrew .cargo/registry/cache
Library/Caches/go-build go/pkg/mod Library/Caches/Yarn .cache/yarn
Library/Developer/Xcode/DerivedData .cache/puppeteer Library/Caches/ms-playwright
.cache/ms-playwright .cache/camoufox Library/Caches/camoufox
.cache/chrome-devtools-mcp""".split()
SUPPORT = 'Library/Application Support'
STATE = ['Library/Developer/Xcode/' + x + ' DeviceSupport' for x in ('iOS', 'watchOS')]
STATE += ['.cache/huggingface', '.ollama/models', 'Library/Caches/JetBrains', SUPPORT + '/Code/User/History',
          SUPPORT + '/Cursor/User/History', SUPPORT + '/JetBrains']
VM = ['Parallels', 'Documents/Parallels', 'Virtual Machines.localized', 'vm_bundles',
      '.docker', 'Library/Containers/com.docker.docker', 'Library/Group Containers/group.com.docker']


def safe(p):
    try:
        current = HOME
        base = HOME.lstat()
        info = base
        for part in p.relative_to(HOME).parts:
            if part == '..' or stat.S_ISLNK(info.st_mode):
                return False
            current = current / part
            info = current.lstat()
            if info.st_dev != base.st_dev:
                return False
        return not stat.S_ISLNK(info.st_mode) and info.st_uid == os.getuid()
    except (OSError, RuntimeError, ValueError):
        return False


def record(group, p):
    if not safe(p):
        emit('protected or unavailable', str(p))
        return
    output = run('/usr/bin/du', '-skx', str(p))
    size = output.split('\t', 1)[0] if output else ''
    emit(group, str(p), int(size) if size.isdecimal() else 'unknown KiB')


def stale(p):
    if not safe(p):
        return False
    cutoff = time.time() - 604800
    def fail(error):
        raise error
    try:
        if p.stat().st_mtime >= cutoff:
            return False
        for base, dirs, files in os.walk(p, onerror=fail) if p.is_dir() else []:
            for name in dirs + files:
                item = Path(base) / name
                if not safe(item) or item.stat().st_mtime >= cutoff:
                    return False
        return True
    except OSError:
        return False


def versions(folder, executable):
    if not safe(folder):
        return
    try:
        active = Path(shutil.which(executable) or '').resolve(strict=True)
        if active.parent != folder or not active.is_file() or not safe(active):
            raise ValueError
    except (ValueError, RuntimeError, OSError):
        emit('unknown version, skip', str(folder))
        return
    for item in children(folder):
        if not safe(item):
            emit('skip', str(item))
            continue
        record('A old? verify' if item.is_file() and not item.samefile(active)
               and item.stat().st_mtime < active.stat().st_mtime else 'keep', item)


CHAT = ('chat', 'telegram', 'tencent', 'signal', 'whatsapp', 'slack', 'discord', 'messages', 'qq')
SCOPES = ('caches', 'installers', 'apps', 'updates', 'versions', 'trash',
          'snapshots', 'developer', 'vm', 'dots')


def inventory(scopes):
    folders = ['Application Support', 'Caches']
    if 'apps' in scopes:
        folders += ['Containers', 'Preferences', 'Saved Application State',
                    'HTTPStorages', 'WebKit', 'Logs', 'Removed App Backups']
    for name in folders:
        root = HOME / 'Library' / name
        if not safe(root):
            emit('unknown', str(root))
            continue
        for p in children(root):
            updater = name in ('Caches', 'Application Support') and p.name.endswith(
                ('.ShipIt', '.Squirrel', '-updater'))
            if 'apps' not in scopes and not updater:
                continue
            if any(word in p.name.casefold() for word in CHAT):
                emit('protected chat', str(p))
                continue
            if p in [HOME / x for x in VM + STATE] or p.name.endswith(('.pvm','.vmwarevm','.utm')):
                emit('protected', str(p))
                continue
            if 'apps' in scopes:
                record('protected updater' if updater else 'B protected until verified', p)
            if updater and 'updates' in scopes and safe(p):
                for child in children(p):
                    if child.name in ('pending','ShipIt_staging') or child.name.startswith('update.'):
                        record('A verify idle' if stale(child) else 'skip recent or unknown', child)


def installers():
    downloads = HOME / 'Downloads'
    if safe(downloads):
        for p in children(downloads):
            if (p.suffix.lower() in ('.iso','.dmg','.pkg')
                    and not any(w in p.name.lower() for w in ('backup','firmware','restore','备份','固件'))
                    and safe(p) and p.is_file()):
                record('C verify installer', p)
    else:
        emit('unknown Downloads')


def scan(scopes):
    scopes = set(scopes)
    if not scopes or not scopes.issubset(SCOPES):
        raise ValueError('explicit storage scopes required')
    data = '/System/Volumes/Data'
    baseline = run('/bin/df', '-k', data)
    if not baseline:
        sys.exit('No Data baseline')
    fields = baseline.splitlines()[-1].split()
    if len(fields) < 4 or not fields[3].isdigit():
        sys.exit('Unknown Data baseline')
    emit('baseline KiB available', int(fields[3]))
    for scope, group, names in [('caches', 'A', CACHE), ('developer', 'D individual', STATE),
                                ('vm', 'protected VM', VM), ('trash', 'protected Trash', ['.Trash'])]:
        if scope in scopes:
            for name in names:
                record(group, HOME / name)
    if 'versions' in scopes:
        versions(HOME / '.local/share/claude/versions', 'claude')
    if scopes & {'apps', 'updates'}:
        inventory(scopes)
    if 'dots' in scopes:
        for root in (HOME, HOME / 'Library'):
            if safe(root):
                for p in children(root):
                    if p.name.startswith('.') and safe(p) and p.is_dir():
                        record('protected dot directory', p)
    if 'installers' in scopes:
        installers()
    if 'snapshots' in scopes:
        snaps = run('/usr/bin/tmutil', 'listlocalsnapshots', '/')
        emit('protected local snapshots', len(snaps.splitlines()[1:]) if snaps else 'unknown')

    emit('protect all other downloads, backups, firmware, chats, credentials and personal files')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--scope', choices=SCOPES, nargs='+', required=True)
    args = parser.parse_args()
    guard()
    scan(args.scope)
