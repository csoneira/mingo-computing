"""Cron watchdog for the installed, loopback-only dashboard."""
from pathlib import Path
import argparse
import fcntl
import http.client
import socket
import subprocess
import sys
import time

APP=Path(__file__).resolve().parent
PORT=8765


def probe():
    """Return absent, dashboard, or occupied; never signal another process."""
    try:
        with socket.create_connection(("127.0.0.1",PORT),timeout=1):
            pass
    except ConnectionRefusedError:
        return "absent"
    except OSError:
        return "occupied"
    conn=http.client.HTTPConnection("127.0.0.1",PORT,timeout=2)
    try:
        conn.request("GET","/")
        response=conn.getresponse()
        return "dashboard" if response.status==200 and b"MINGO Live Dashboard" in response.read(65536) else "occupied"
    except (OSError,http.client.HTTPException):
        return "occupied"
    finally:
        conn.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verbose",action="store_true")
    args=parser.parse_args()
    with (APP/"server.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            if args.verbose:
                print("Managed dashboard process holds the lock.")
            return 0
        state=probe()
        if state=="dashboard":
            if args.verbose:
                print("Dashboard already listening on 127.0.0.1:8765.")
            return 0
        if state!="absent":
            print("Port 8765 occupied or unavailable; no process stopped.",file=sys.stderr)
            return 1
        if not (APP/"cache/index.json").is_file():
            raise RuntimeError("Dashboard snapshot unavailable")
        with (APP/"server.log").open("ab") as log:
            # The child retains this lock for its lifetime, even after cron exits.
            proc=subprocess.Popen([sys.executable,"-B",str(APP/"server.py"),
                "--cache",str(APP/"cache"),"--port",str(PORT)],
                cwd=APP,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
                start_new_session=True,pass_fds=(lock.fileno(),))
        for _ in range(20):
            if proc.poll() is not None:
                print("Dashboard startup failed; inspect server.log.",file=sys.stderr)
                return 1
            if probe()=="dashboard":
                print(f"Dashboard started, PID {proc.pid}.")
                return 0
            time.sleep(.1)
        print("Dashboard launched but HTTP not confirmed; inspect server.log.",file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
