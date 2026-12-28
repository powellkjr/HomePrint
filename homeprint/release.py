import os, re, sys, subprocess, pathlib, tempfile, zipfile, hashlib, json
from .version import VERSION

def run(*args):
    return subprocess.check_output(args).decode().strip()

def git(*args):
    return run('git', *args)

def downloads():
    return pathlib.Path(os.environ.get('HOMEPRINT_DOWNLOADS', pathlib.Path.home() / 'Downloads'))

def select(explicit):
    def version(p):
        m = re.fullmatch(r'HomePrint-update-v(\d+(?:\.\d+)+)\.py', p.name)
        return tuple(map(int,m[1].split('.'))) if m else ()
    current = tuple(map(int, VERSION.split('.')))
    candidates = [pathlib.Path(explicit)] if explicit else list(downloads().glob('HomePrint-update-v*.py'))
    for p in sorted(candidates, key=version, reverse=True):
        if version(p) <= current or not p.is_file(): continue
        result = subprocess.run([sys.executable, str(p), '--check'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(result.stdout.strip(), file=sys.stderr)
        if result.returncode == 0:
            print(p.resolve()); return
    if explicit: raise SystemExit('No compatible newer Python installer')
    print('No compatible newer Python installer (installed '+VERSION+')', file=sys.stderr)

def export(mode):
    if mode not in ('', 'local'): raise SystemExit('Usage: homeprint export [local]')
    if not mode:
        subprocess.run([sys.executable,'-m','unittest','discover','-s','tests'],check=True)
        # Stage only recognized source paths; never stage runtime data or arbitrary new files.
        names = subprocess.check_output(['git','ls-files','-z','--cached','--others','--exclude-standard']).decode().split('\0')
        def safe(n):
            p=pathlib.PurePosixPath(n)
            return bool(n) and not any(x.lower() in ('data','.env','credentials.json','token.json','config.json','__pycache__') or x.startswith('.env.') for x in p.parts) and (p.parts[0] in ('homeprint','tests','ai','docs','.github','examples') or n in ('homeprint-control.sh','README.md','.gitignore','requirements-calendar.txt'))
        allowed=sorted(set(n for n in names if safe(n)))
        # Refuse pre-staged unrelated files rather than silently committing them.
        staged=subprocess.check_output(['git','diff','--cached','--name-only','-z']).decode().split('\0')
        if any(n and not safe(n) for n in staged): raise SystemExit('Unrelated staged files; review Git index first')
        if allowed: subprocess.run(['git','add','--',*allowed],check=True)
        if subprocess.run(['git','diff','--cached','--quiet']).returncode == 1:
            subprocess.run(['git','commit','-m','HomePrint v'+VERSION],check=True)
        branch=git('branch','--show-current')
        if not branch: raise SystemExit('Cannot push detached HEAD')
        subprocess.run(['git','push','origin',branch],check=True)
    committed=git('show','HEAD:homeprint/version.py')
    if not re.search(r'^VERSION\s*=\s*["\']'+re.escape(VERSION)+r'["\']',committed,re.M): raise SystemExit('Installed version is not committed')
    dest=downloads()/('HomePrint-v'+VERSION+'.zip'); dest.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=dest.parent); os.close(fd)
    try:
        subprocess.run(['git','archive','--format=zip','-o',tmp,'HEAD'],check=True)
        with zipfile.ZipFile(tmp,'a') as z:
            hashes={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if not n.endswith('/')}
            z.writestr('release-manifest.json',json.dumps({'version':VERSION,'commit':git('rev-parse','HEAD'),'sha256':hashes},indent=2))
        os.replace(tmp,dest)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    print(VERSION,git('rev-parse','HEAD'),dest)

if __name__=='__main__':
    try:
        {'select':select,'export':export}[sys.argv[1]](sys.argv[2] if len(sys.argv)>2 else '')
    except subprocess.CalledProcessError as e: raise SystemExit(e.returncode)
