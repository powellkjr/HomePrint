import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from homeprint import pi_install as pi, pi_deploy
from homeprint.version import VERSION
from homeprint.pdfprint import make_pdf
from homeprint.tickets import document


class PiInstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.archive = self.dir / 'release.zip'
        self.content = {
            'homeprint/version.py': f'VERSION = "{VERSION}"\n'.encode(),
            'homeprint/pi_install.py': b'# installer',
            'homeprint/homeprint.service': b'# service',
            'homeprint/pi-control.sh': b'#!/bin/bash\n',
            'homeprint/__main__.py': b'# app',
            'examples/config.json': b'{}',
            'requirements-calendar.txt': b'',
        }

    def make_archive(self, extra=None, corrupt=False):
        content = dict(self.content)
        content.update(extra or {})
        hashes = {k: hashlib.sha256(v).hexdigest() for k, v in content.items()}
        if corrupt:
            hashes['homeprint/version.py'] = 'bad'
        with zipfile.ZipFile(self.archive, 'w') as z:
            for k, v in content.items():
                z.writestr(k, v)
            z.writestr(pi.MANIFEST, json.dumps({'version': VERSION, 'sha256': hashes}))

    def test_valid_manifest(self):
        self.make_archive()
        _, manifest = pi.inspect_archive(self.archive)
        self.assertEqual(manifest['version'], VERSION)

    def test_rejects_path_traversal_and_private_data(self):
        for name in ('../escape.py', 'data/config.json', 'homeprint/token.json', 'homeprint/.env',
                     'homeprint/../escape.py', 'homeprint\\x.py'):
            with self.subTest(name=name):
                self.make_archive({name: b'x'})
                with self.assertRaises(ValueError):
                    pi.inspect_archive(self.archive)

    def test_rejects_tampered_manifest(self):
        self.make_archive(corrupt=True)
        with self.assertRaisesRegex(ValueError, 'checksum'):
            pi.inspect_archive(self.archive)

    def test_refuses_existing_install_before_changes(self):
        self.make_archive()
        existing = self.dir / 'existing'
        existing.mkdir()
        with patch.object(pi, 'require_root'), patch.object(pi.os, 'umask'), patch.object(pi, 'BASE', existing), patch.object(pi, 'ensure_account') as account:
            with self.assertRaisesRegex(ValueError, 'Existing HomePrint'):
                pi.install(self.archive)
            account.assert_not_called()

    def test_deploy_rejects_bad_host_before_ssh(self):
        self.make_archive()
        with patch.object(pi_deploy.subprocess, 'check_output') as ssh:
            with self.assertRaises(ValueError):
                pi_deploy.deploy(self.archive, 'user@host;bad')
            ssh.assert_not_called()

    def test_deploy_transfers_release_and_installer_without_data(self):
        self.make_archive()
        with patch.object(pi_deploy.shutil, 'which', return_value='/usr/bin/tool'), patch.object(
            pi_deploy.subprocess, 'check_output', return_value='/tmp/homeprint-deploy.AbCdEf1234\n'
        ), patch.object(pi_deploy.subprocess, 'run') as calls:
            pi_deploy.deploy(self.archive, 'user@pi')
            scp, install, cleanup = [c.args[0] for c in calls.call_args_list]
            self.assertEqual(scp[:3], ['scp', 'release.zip', 'pi_install.py'])
            self.assertIn('sudo /usr/bin/python3 -I', install[-1])
            self.assertTrue(cleanup[-1].startswith('rm -rf -- /tmp/homeprint-deploy.'))

    def test_pdf_session_smoke(self):
        c = {'recipients': {}, 'rules': []}
        t = {'id':'sample','title':'Organize shelf','estimate_minutes':50}
        doc = document(t,c)
        self.assertEqual(doc['items'][-1]['session_boxes'], [20,20,10])
        self.assertTrue(make_pdf([doc],c).startswith(b'%PDF'))

    def test_unit_is_loopback_and_unprivileged(self):
        unit = (Path(__file__).resolve().parents[1] / 'homeprint/homeprint.service').read_text()
        for expected in ('User=homeprint', 'Environment=HOMEPRINT_BIND=127.0.0.1',
                         'StateDirectory=homeprint', 'Restart=on-failure', 'ProtectSystem=strict'):
            self.assertIn(expected, unit)
