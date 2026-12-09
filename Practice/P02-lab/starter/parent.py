"""P02 parent process.

Starts child.py as a new process and waits for it to finish.

Run from the P02-lab folder:
    Windows:        py -3 -u .\\starter\\parent.py
    Linux / macOS:  python3 -u ./starter/parent.py
"""

import os
import subprocess
import sys
from pathlib import Path

CHILD = Path(__file__).resolve().parent / "child.py"


def main() -> int:
    print(f"[parent] PID={os.getpid()}  starting the child...")

    # Popen asks the OS to create a new process.
    # On Windows this uses CreateProcess; on Linux/macOS it uses fork+exec or posix_spawn.
    # sys.executable = the same Python interpreter that runs this parent.
    # A list of arguments (not one string) means no shell is involved.
    child = subprocess.Popen([sys.executable, "-u", str(CHILD)])
    print(f"[parent] child started with PID={child.pid}; now waiting for it to end")

    # wait() BLOCKS the parent until the child terminates.
    exit_code = child.wait()

    # This line can only run after the child has ended - wait() guarantees that order.
    print(f"[parent] child {child.pid} ended. Child exit code: {exit_code}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
