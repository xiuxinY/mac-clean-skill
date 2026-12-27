"""Only temporary fixtures. Never invoke live inventory commands."""
import io
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import audit_launch_btm as launch
import common
import storage


@unittest.skipUnless(sys.platform == 'darwin', 'macOS tools required')
class NativeFixtures(unittest.TestCase):
    def test_native_plutil_and_du(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as output:
            root = Path(tmp).resolve()
            target = root / 'demo'
            target.touch()
            fixture = root / 'fixture.plist'
            data = plistlib.dumps({'Label':'demo.fixture', 'Program':str(target)})
            self.assertIn(b'<!DOCTYPE', data)
            fixture.write_bytes(data)
            with patch.object(common, 'HOME', root), patch.object(storage, 'HOME', root):
                launch.inspect(fixture, {'demo.fixture'})
                storage.record('fixture', root)
            self.assertIn('"loaded"', output.getvalue())
            self.assertIn('"present"', output.getvalue())
            self.assertRegex(output.getvalue(), r'\["fixture", "~", [0-9]+\]')
            self.assertEqual(fixture.read_bytes(), data)
            self.assertEqual(set(root.iterdir()), {fixture, target})
