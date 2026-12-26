import subprocess, sys, time
from pathlib import Path

def snapshot():
    return {str(p):p.stat().st_mtime_ns for p in Path(__file__).parent.rglob("*") if p.suffix in (".py", ".css", ".html")}
def main():
    child=None
    try:
        while True:
            before=snapshot()
            child=subprocess.Popen([sys.executable,"-m","homeprint"])
            while snapshot()==before:
                if child.poll() is not None: return child.returncode
                time.sleep(0.7)
            print("Source changed; restarting HomePrint",flush=True)
            child.terminate(); child.wait()
    except KeyboardInterrupt: return 0
    finally:
        if child is not None and child.poll() is None: child.terminate(); child.wait()
if __name__ == "__main__": sys.exit(main())
