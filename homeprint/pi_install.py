"""First-time dedicated HomePrint installation. No changes to Pi-hole or DNS.

This file is also runnable on its own by the Debian system Python.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

BASE = Path('/opt/homeprint')
APP = BASE / 'app'
VENV = BASE / 'venv'
STATE = Path('/var/lib/homeprint')
UNIT = Path('/etc/systemd/system/homeprint.service')
CONTROL = Path('/usr/local/bin/homeprint')
MARKER = BASE / '.homeprint-installed'
SERVICE = 'homeprint.service'
VERSION_FILE = 'homeprint/version.py'
MANIFEST = 'release-manifest.json'
SOURCE_DIRS = {'homeprint', 'tests', 'ai', 'docs', '.github', 'examples'}
SOURCE_ROOT = {'homeprint-control.sh', 'README.md', 'RELEASE-v0.2.4.md',
               '.gitignore', '.gitattributes', 'requirements-calendar.txt'}


def digest(content):
    return hashlib.sha256(content).hexdigest()


def allowed_file(name):
    p = PurePosixPath(name)
    if not name or name != p.as_posix() or p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name:
        return False
    if name == MANIFEST:
        return True
    if any(x.lower() in {'data', 'credentials.json', 'token.json', '__pycache__', '.venv', '.git'} or
           x.lower().startswith('.env') for x in p.parts):
        return False
    if p.name.lower() == 'config.json' and name != 'examples/config.json':
        return False
    if len(p.parts) == 1:
        return name in SOURCE_ROOT
    return p.parts[0] in SOURCE_DIRS and p.suffix.lower() in {
        '.py', '.js', '.css', '.html', '.md', '.json', '.txt', '.sh', '.service', '.yml', '.yaml'
    }


def inspect_archive(path):
    """Return validated content and manifest; never extract unsafe paths."""
    with zipfile.ZipFile(path) as z:
        content = {}
        entries = z.infolist()
        if len(entries) > 1000 or sum(i.file_size for i in entries) > 25_000_000:
            raise ValueError('Unexpectedly large source archive')
        for item in entries:
            name = item.filename
            if item.is_dir():
                # Directory entries are not extracted, but inspect their path.
                p = PurePosixPath(name.rstrip('/'))
                if p.is_absolute() or '..' in p.parts or '\\' in name:
                    raise ValueError('Unsafe archive directory')
                continue
            kind = stat.S_IFMT(item.external_attr >> 16)
            if kind not in (0, stat.S_IFREG) or not allowed_file(name) or name in content:
                raise ValueError('Unexpected archive entry: ' + name)
            content[name] = z.read(item)
    required = {VERSION_FILE, MANIFEST, 'homeprint/pi_install.py', 'homeprint/homeprint.service',
                'homeprint/pi-control.sh', 'homeprint/__main__.py', 'examples/config.json',
                'requirements-calendar.txt'}
    if not required <= content.keys():
        raise ValueError('Incomplete release archive: ' + ', '.join(sorted(required - content.keys())))
    manifest = json.loads(content[MANIFEST])
    m = re.fullmatch(r'\s*VERSION\s*=\s*"([0-9]+(?:\.[0-9]+)+)"\s*', content[VERSION_FILE].decode())
    if not m or manifest.get('version') != m[1]:
        raise ValueError('Version and release manifest do not agree')
    expected = {k: digest(v) for k, v in content.items() if k != MANIFEST}
    if manifest.get('sha256') != expected:
        raise ValueError('Release manifest checksum or file list mismatch')
    if tuple(map(int, m[1].split('.'))) < (0, 3, 8):
        raise ValueError('Release does not support Pi installation')
    return content, manifest


def run(*args, **kwargs):
    subprocess.run([str(x) for x in args], check=True, **kwargs)


def exists(path):
    return path.exists() or path.is_symlink()


def require_root():
    if sys.platform != 'linux' or os.geteuid() != 0:
        raise ValueError('Run the installer with sudo on the Debian Pi')


def check_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 8088))


def ensure_account():
    import grp
    import pwd
    try:
        user = pwd.getpwnam('homeprint')
    except KeyError:
        run('useradd', '--system', '--user-group', '--home-dir', STATE,
            '--shell', '/usr/sbin/nologin', 'homeprint')
        user = pwd.getpwnam('homeprint')
    if (user.pw_uid == 0 or user.pw_uid >= 1000 or user.pw_dir != str(STATE)
            or user.pw_shell not in ('/usr/sbin/nologin', '/sbin/nologin')
            or grp.getgrgid(user.pw_gid).gr_name != 'homeprint'):
        raise ValueError('Existing homeprint account is not the expected dedicated system account')
    return user


def health(version=None, attempts=15):
    if version is None:
        from homeprint.version import VERSION
        version = VERSION
    base = 'http://127.0.0.1:8088'
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for attempt in range(attempts):
        try:
            with opener.open(base + '/health', timeout=3) as response:
                if response.read().decode().strip() != 'HomePrint ' + version:
                    raise ValueError('Unexpected process or HomePrint version on port 8088')
            break
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(1)
    for route in ('/', '/tickets', '/locations', '/rules', '/quick', '/export'):
        with opener.open(base + route, timeout=8) as response:
            if response.status != 200 or not response.read(4_000_000):
                raise ValueError('HTTP smoke test failed: ' + route)
        print('OK', route)
    print('HomePrint', version, 'is healthy')


def install(archive):
    require_root()
    os.umask(0o022)
    content, manifest = inspect_archive(archive)
    version = manifest['version']
    # Do not overwrite a previous install, even a partial one.
    if any(exists(p) for p in (BASE, UNIT, CONTROL)):
        raise ValueError('Existing HomePrint install or conflicting paths. No files changed; updates will use a separate workflow.')
    if sys.version_info < (3, 10):
        raise ValueError('Python 3.10 or newer is required')
    for cmd in ('systemctl', 'useradd', 'runuser'):
        if not shutil.which(cmd):
            raise ValueError('Missing required command: ' + cmd)
    check_port()
    # Confirm systemd is the actual service manager before writing anything.
    if not Path('/run/systemd/system').is_dir():
        raise ValueError('A running systemd system is required')
    user = ensure_account()
    if exists(STATE):
        s = STATE.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid != user.pw_uid or s.st_gid != user.pw_gid or s.st_mode & 0o077:
            raise ValueError('Existing state directory ownership or permissions are unexpected; no data changed')
    # Only remove paths we created on a failed initial installation.
    made_base = made_unit = made_control = False
    try:
        BASE.mkdir(mode=0o755)
        made_base = True
        APP.mkdir(mode=0o755)
        for name, data in content.items():
            target = APP / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o644)
        print('Creating isolated Python environment', flush=True)
        try:
            run(sys.executable, '-m', 'venv', VENV)
        except subprocess.CalledProcessError:
            raise ValueError('Virtual environment creation failed. Check sudo apt install python3-venv.')
        python = VENV / 'bin/python'
        run(python, '-m', 'pip', 'install', '-r', APP / 'requirements-calendar.txt', 'reportlab')
        run(python, '-m', 'pip', 'check')
        print('Running tests as the unprivileged service account', flush=True)
        with tempfile.TemporaryDirectory(prefix='homeprint-test-') as temp:
            os.chown(temp, user.pw_uid, user.pw_gid)
            run('runuser', '-u', 'homeprint', '--', 'env', 'HOMEPRINT_DATA=' + temp,
                'PYTHONDONTWRITEBYTECODE=1', python, '-m', 'unittest', 'discover', '-s', 'tests',
                cwd=APP)
        # StateDirectory creates the private data directory at service start.
        # Existing data, if present, is never copied or overwritten by the installer.
        with UNIT.open('xb') as f:
            made_unit = True
            f.write(content['homeprint/homeprint.service'].replace(b'\r\n', b'\n'))
        with CONTROL.open('xb') as f:
            made_control = True
            f.write(content['homeprint/pi-control.sh'].replace(b'\r\n', b'\n'))
        CONTROL.chmod(0o755)
        UNIT.chmod(0o644)
        run('systemctl', 'daemon-reload')
        run('systemctl', 'enable', '--now', SERVICE)
        health(version)
        MARKER.write_text(version + '\n')
        print('Installed HomePrint ' + version + '. Private state: ' + str(STATE))
    except BaseException:
        print('Installation failed. Removing only newly installed software; private data is retained.', file=sys.stderr)
        if made_unit:
            stopped = subprocess.run(['systemctl', 'stop', SERVICE], check=False)
            if stopped.returncode != 0:
                print('Could not confirm the service stopped. Leaving installed software for manual inspection.', file=sys.stderr)
                raise
            subprocess.run(['systemctl', 'disable', SERVICE], check=False)
            UNIT.unlink(missing_ok=True)
            subprocess.run(['systemctl', 'daemon-reload'], check=False)
        if made_control:
            CONTROL.unlink(missing_ok=True)
        if made_base:
            shutil.rmtree(BASE)
        raise


def uninstall():
    require_root()
    if not MARKER.is_file() or not UNIT.is_file():
        raise ValueError('No recognized HomePrint installation; nothing removed')
    run('systemctl', 'disable', '--now', SERVICE)
    UNIT.unlink()
    CONTROL.unlink(missing_ok=True)
    run('systemctl', 'daemon-reload')
    shutil.rmtree(BASE)
    print('HomePrint software removed. Private data and service account retained at ' + str(STATE))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('health')
    sub.add_parser('uninstall')
    for name in ('inspect', 'install'):
        command = sub.add_parser(name)
        command.add_argument('archive', type=Path)
    args = parser.parse_args()
    try:
        if args.action == 'inspect':
            _, manifest = inspect_archive(args.archive)
            print('Verified release ' + manifest['version'])
        elif args.action == 'install':
            install(args.archive)
        elif args.action == 'health':
            health()
        else:
            uninstall()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        parser.exit(1, 'HomePrint: ' + str(exc) + '\n')


if __name__ == '__main__':
    main()
