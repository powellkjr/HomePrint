import os, subprocess, sys, time
from pathlib import Path
ROOT=Path(os.environ.get("HOMEPRINT_DATA","data"))
RUN=ROOT/"dev.running"
STOP=ROOT/"dev.stop"
def snapshot():
    return {str(p):p.stat().st_mtime_ns for p in Path(__file__).parent.rglob("*") if p.suffix in (".py", ".css", ".html", ".js")}
def main():
    ROOT.mkdir(parents=True,exist_ok=True)
    try:
        with RUN.open("x") as f: f.write(str(os.getpid()))
    except FileExistsError: raise SystemExit("Already running or stale data/dev.running marker")
    child=None
    try:
        STOP.unlink(missing_ok=True)
        while not STOP.exists():
            before=snapshot()
            child=subprocess.Popen([sys.executable,"-m","homeprint"])
            while not STOP.exists() and snapshot()==before:
                if child.poll() is not None: return child.returncode
                time.sleep(0.5)
            child.terminate(); child.wait()
            if not STOP.exists(): print("Source changed; restarting HomePrint",flush=True)
    except KeyboardInterrupt: return 0
    finally:
        if child is not None and child.poll() is None: child.terminate(); child.wait()
        STOP.unlink(missing_ok=True); RUN.unlink(missing_ok=True)
if __name__ == "__main__": sys.exit(main())
