import io
import json
import os
from pathlib import Path
import plistlib
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import common
import storage
import audit_launch_btm as launch
import audit_tcc_orphans as tcc


class Audit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for module in (common, launch, storage, tcc):
            p = patch.object(module, 'HOME', self.root)
            p.start()
            self.addCleanup(p.stop)
        self.out = io.StringIO()
        cm = redirect_stdout(self.out)
        cm.__enter__()
        self.addCleanup(cm.__exit__, None, None, None)

    def test_btm(self):
        with patch.object(launch, 'status', return_value='unknown'):
            launch.btm('URL: file:///Volumes/Fake/Test%20App.app\n  URL: file:///Applications/A.app\nPath: /Users/Fake/.Trash/B.app')
            launch.btm(None)
        output = self.out.getvalue()
        for key in ('volume','application','Trash','unknown','Test App'):
            self.assertIn(key, output)
        self.assertNotIn('Fake', output)

    def test_permission(self):
        with patch.object(Path,'stat',side_effect=PermissionError):
            self.assertEqual(common.status(self.root),'unknown')
        with patch.object(Path,'stat',side_effect=FileNotFoundError):
            self.assertEqual(common.status('/Volumes/Fake/A'),'unknown')

    def test_escape(self):
        common.emit(str(self.root / '$(false)\n\x1b'))
        self.assertEqual(json.loads(self.out.getvalue()), ['~/$(false)\n\x1b'])
        self.assertEqual(len(self.out.getvalue().splitlines()), 1)

    def test_plist(self):
        p = self.root / 'test.plist'
        p.write_bytes(b'legacy\\\nsyntax')
        for obj, expected in [({},'placeholder'),({'Label':'test','Program':str(self.root)},'loaded')]:
            with patch.object(launch,'run',side_effect=['OK',plistlib.dumps(obj).decode()]):
                launch.inspect(p, {'test'})
            self.assertIn(expected,self.out.getvalue())
        with patch.object(launch,'run',return_value=None):
            launch.inspect(p,None)
        self.assertIn('lint failed',self.out.getvalue())

    def test_sqlite(self):
        p = self.root / 'TCC #?.db'
        c = sqlite3.connect(str(p))
        c.execute('CREATE TABLE access(service,client,client_type,auth_value,secret)')
        c.execute("INSERT INTO access VALUES ('s','demo.app',0,2,'private')")
        c.commit()
        c.close()
        before = p.read_bytes(), p.stat().st_mtime_ns
        self.assertEqual(tcc.rows(p), [('s','demo.app',0,2)])
        self.assertEqual(before,(p.read_bytes(),p.stat().st_mtime_ns))
        self.assertEqual(list(self.root.iterdir()),[p])
        Path(str(p)+'-wal').touch()
        with self.assertRaises(ValueError):
            tcc.rows(p)

    def test_helper(self):
        folder = self.root / '.demo/A.app/Contents/Helpers/B.app/Contents'
        folder.mkdir(parents=True)
        (folder/'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier':'demo.helper'}))
        ids = tcc.bundles([self.root])
        with patch.object(tcc,'run',return_value=None) as cmd:
            self.assertIn('keep',tcc.evidence('demo.helper',0,ids,None))
            self.assertIn('unknown',tcc.evidence('a.b" || *',0,ids,None))
            cmd.assert_not_called()
            self.assertIn('unconfirmed',tcc.evidence('demo.other',0,ids,None))

    def test_storage(self):
        d = self.root / 'Downloads'
        d.mkdir()
        for name in ['a.dmg','b.zip','firmware.iso','c.pkg','backup.dmg']:
            (d/name).touch()
        (d/'link.pkg').symlink_to(d/'a.dmg')
        with patch.object(storage,'run',side_effect=lambda *a: 'fs 10 3 7' if a[0]=='/bin/df' else '1\tfile'), patch.object(storage.shutil,'which',return_value=None):
            storage.scan(['caches','installers'])
        result = self.out.getvalue()
        self.assertEqual(result.count('C verify installer'),2)
        self.assertNotIn('link.pkg',result)
        self.assertNotIn('b.zip',result)

    def test_active(self):
        active = self.root/'1'
        active.touch()
        (self.root/'9').touch()
        os.utime(self.root/'9',(1,1))
        with patch.object(storage.shutil,'which',return_value=str(active)):
            storage.versions(self.root,'demo')
        self.assertIn('["keep", "~/1"',self.out.getvalue())
        self.assertFalse(storage.stale(self.root))

    def test_groups(self):
        data = [('s','demo.one',0,2), ('s','demo.two',0,0)]
        with patch.object(tcc,'rows',side_effect=[data,PermissionError()]), \
                patch.object(tcc,'bundles',return_value=set()), \
                patch.object(tcc,'loaded',return_value=set()), \
                patch.object(tcc,'run',return_value=''):
            tcc.scan()
        output = [json.loads(row) for row in self.out.getvalue().splitlines()]
        self.assertEqual([row[1] for row in output[:2]],['Allowed','Denied'])
        self.assertIn('unknown',output[-1][1])

    def test_links(self):
        link = self.root/'broken'
        link.symlink_to(self.root/'absent')
        with patch.object(launch,'children',side_effect=[[],[],[],[],[],[],[link]]), \
                patch.object(launch,'run',return_value=None):
            launch.scan()
        self.assertIn('missing',self.out.getvalue())

    def test_recent_nested(self):
        (self.root/'pending').touch()
        os.utime(self.root,(1,1))
        self.assertFalse(storage.stale(self.root))
        os.utime(self.root/'pending',(1,1))
        self.assertTrue(storage.stale(self.root))

    def test_scope_access(self):
        downloads = self.root / 'Downloads'
        downloads.mkdir()
        (downloads / 'sample.pkg').touch()
        for name in ['Library/Application Support/Signal', '.private', '.Trash',
                     '.cache/huggingface', 'Library/Caches/pip', 'Parallels']:
            (self.root / name).mkdir(parents=True)
        allowed = {self.root / name for name in storage.CACHE} | {downloads, downloads / 'sample.pkg'}
        def command(*args):
            if args == ('/bin/df', '-k', '/System/Volumes/Data'):
                return 'fs 10 3 7'
            self.assertEqual(args[:2], ('/usr/bin/du', '-skx'))
            self.assertIn(Path(args[2]), allowed)
            return '1\tfixture'
        with patch.object(storage, 'run', side_effect=command) as run, \
                patch.object(storage, 'children', wraps=common.children) as listing, \
                patch.object(storage, 'safe', wraps=storage.safe) as checks, \
                patch.object(storage, 'versions') as versions:
            for invalid in ([], ['all']):
                with self.assertRaises(ValueError):
                    storage.scan(invalid)
            run.assert_not_called()
            storage.scan(['caches', 'installers'])
            listing.assert_called_once_with(downloads)
            versions.assert_not_called()
            self.assertEqual({call.args[0] for call in checks.call_args_list}, allowed)
        self.assertIn('sample.pkg', self.out.getvalue())

    def test_no_link_traversal(self):
        outside = self.root / 'outside'
        contents = outside / 'Y.app/Contents'
        contents.mkdir(parents=True)
        plist = contents / 'Info.plist'
        plist.write_bytes(plistlib.dumps({'CFBundleIdentifier': 'demo.outside'}))
        apps = self.root / 'Applications'
        apps.symlink_to(outside)
        real = self.root / 'real'
        real.mkdir()
        (real / 'child').symlink_to(outside)
        (real / 'X.app').mkdir()
        (real / 'X.app/Contents').symlink_to(contents)
        (real / 'Z.app/Contents').mkdir(parents=True)
        (real / 'Z.app/Contents/Info.plist').symlink_to(plist)
        visited = []
        original = os.listdir
        def track(fd):
            visited.append(os.fstat(fd).st_ino)
            return original(fd)
        with patch.object(os, 'listdir', side_effect=track), patch.object(plistlib, 'loads') as parse:
            self.assertFalse(tcc.bundles([apps, apps / 'Y.app', real]))
            self.assertIn('unknown', tcc.path_evidence(str(apps / 'Y.app')))
            parse.assert_not_called()
        self.assertTrue(visited)
        self.assertTrue(set(visited).isdisjoint(p.stat().st_ino for p in (outside, contents.parent, contents)))

    def test_hidden_roots(self):
        with patch.object(tcc, 'rows', side_effect=[[('s','demo.client',0,2)], PermissionError()]), \
                patch.object(tcc, 'bundles', return_value=set()) as roots, \
                patch.object(tcc, 'loaded', return_value=None), patch.object(tcc, 'run', return_value=None), \
                patch.object(Path, 'iterdir', side_effect=AssertionError('unexpected home listing')):
            tcc.scan()
        roots.assert_called_once_with([Path('/Applications'), Path('/System/Applications'),
                                       self.root / 'Applications', self.root / '.local/share/applications'])
        self.assertIn('unknown, unconfirmed', self.out.getvalue())

    def test_lstat_denial_continues(self):
        bad = self.root / 'bad.plist'
        good = self.root / 'good.plist'
        good.touch()
        link = self.root / 'good-link'
        link.symlink_to(good)
        original = Path.lstat
        def check(p):
            if p == bad:
                raise PermissionError
            return original(p)
        with patch.object(Path, 'lstat', check), \
                patch.object(launch, 'children', side_effect=[[bad, good], [], [], [], [], [bad, link], []]), \
                patch.object(launch, 'run', side_effect=[None,'OK',plistlib.dumps({}).decode(),None]):
            launch.scan()
        for key in ('unknown plist','placeholder','unknown link','good-link'):
            self.assertIn(key, self.out.getvalue())

    def test_encoded_private_paths(self):
        for path in ['file:///users/FakeName/Secret.app', '/UsErS/FakeName/Secret.app',
                     'file%3A%2F%2F%2F%75sers%2FFake%4Eame%2FSecret.app',
                     '%252FUSERS%252FFakeName%252FSecret.app', '/VOLUMES/FakeName/X']:
            common.emit(path)
        for row in self.out.getvalue().splitlines():
            self.assertIn('<private>', row)
            self.assertNotIn('Fake', row)

    def test_chat_precedes_updater(self):
        for name in ('Library/Caches', storage.SUPPORT):
            pending = self.root / name / 'Signal-updater/pending'
            pending.mkdir(parents=True)
            os.utime(pending, (1,1))
        with patch.object(storage, 'run', return_value='fs 10 3 7') as cmd, \
                patch.object(storage, 'stale') as inspect:
            storage.scan(['apps', 'updates'])
            inspect.assert_not_called()
            cmd.assert_called_once()
        self.assertEqual(self.out.getvalue().count('protected chat'), 2)
        self.assertNotIn('pending', self.out.getvalue())

    def test_wrapper_requires_scope(self):
        wrapper = Path(__file__).resolve().parents[1] / 'scripts/audit_storage.sh'
        for args in ([], ['--scope', 'invalid']):
            result = subprocess.run(['bash', str(wrapper)] + args, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b'--scope', result.stderr)
            self.assertFalse(result.stdout)
        help_text = subprocess.check_output(['bash', str(wrapper), '--help'])
        for scope in storage.SCOPES:
            self.assertIn(scope.encode(), help_text)

    def test_repeated_separator_redaction(self):
        cases = [
            ('Users', '//'), ('uSeRs', '/////'), ('USERS', '/%2f/'),
            ('%55sErS', '%252F%2F/'), ('HOME', '///'), ('Volumes', '//%2F'),
        ]
        for root, separator in cases:
            for prefix in ('/', 'file:///', 'file://///', 'file%3A%2F%2F%2F'):
                for account in ('FakeName', 'Fake%4Eame', '%2546akeName'):
                    common.emit(prefix + root + separator + account + '/a')
        lines = self.out.getvalue().splitlines()
        self.assertEqual(len(lines), len(cases) * 12)
        for line in lines:
            self.assertNotIn('fakename', line.casefold())
            self.assertTrue(json.loads(line)[0].endswith('/<private>/a'), line)

    def test_btm_redaction_preserves_lookup(self):
        raw = '/uSeRs////FakeName/a'
        with patch.object(launch, 'status', return_value='unknown') as lookup:
            launch.btm('URL: file:///uSeRs//%2F/FakeName/a')
            lookup.assert_called_once_with(raw)
        self.assertNotIn('FakeName', self.out.getvalue())
        self.assertIn('<private>', self.out.getvalue())
