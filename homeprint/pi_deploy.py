"""Transfer a packaged release to the Pi and perform first installation."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from .pi_install import inspect_archive
from .version import VERSION
from .release import downloads

def deploy(archive, host):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+@[A-Za-z0-9_.-]+', host) or host.startswith('-'):
        raise ValueError('Expected an SSH destination such as user@192.168.1.200')
    content, manifest = inspect_archive(archive)
    if manifest['version'] != VERSION:
        raise ValueError('Archive version differs from installed development version')
    for cmd in ('ssh', 'scp'):
        if not shutil.which(cmd):
            raise ValueError('Missing command: ' + cmd)
    remote = subprocess.check_output(
        ['ssh', host, 'umask 077; mktemp -d /tmp/homeprint-deploy.XXXXXXXXXX'], text=True
    ).strip()
    if not re.fullmatch(r'/tmp/homeprint-deploy\.[A-Za-z0-9]{10}', remote):
        raise ValueError('Unexpected remote staging directory')
    try:
        with tempfile.TemporaryDirectory(prefix='homeprint-deploy-') as temp:
            folder = Path(temp)
            shutil.copyfile(archive, folder / 'release.zip')
            (folder / 'pi_install.py').write_bytes(content['homeprint/pi_install.py'])
            # Relative source filenames avoid Windows drive-colon parsing in scp.
            subprocess.run(['scp', 'release.zip', 'pi_install.py', host + ':' + remote + '/'],
                           cwd=folder, check=True)
            # Verify again on the Pi, then explicitly use sudo for first installation.
            subprocess.run(['ssh', '-tt', host,
                            f'sudo /usr/bin/python3 -I {remote}/pi_install.py install {remote}/release.zip'],
                           check=True)
    finally:
        subprocess.run(['ssh', host, 'rm -rf -- ' + remote], check=False)
    print('Deployment complete. Open an SSH tunnel: ssh -N -L 18088:127.0.0.1:8088 ' + host)
    print('Then open http://127.0.0.1:18088')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', nargs='?', type=Path, default=downloads() / ('HomePrint-v' + VERSION + '.zip'))
    p.add_argument('--host', default=os.environ.get('HOMEPRINT_PI_HOST', 'piholeuser@192.168.1.200'))
    args = p.parse_args()
    try:
        deploy(args.archive, args.host)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        p.exit(1, 'Deployment failed: ' + str(exc) + '\n')

if __name__ == '__main__':
    main()
