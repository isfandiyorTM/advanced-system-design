"""POSIX only (Linux / macOS): fork, exec and wait as three separate steps.

Windows has no os.fork, so on Windows read the supplied trace at the bottom instead.
Run:  python3 -u ./starter/fork_exec_wait.py
"""

import os
import sys

if not hasattr(os, "fork"):
    print("os.fork is not available on this OS (Windows). See the trace at the bottom of this file.")
    sys.exit(0)

print(f"[before fork] one process, PID={os.getpid()}")

pid = os.fork()                      # 1. FORK: creates a new child process

if pid == 0:
    # We are the CHILD: fork returned 0 here.
    print(f"[child]  fork returned 0, my PID={os.getpid()}, PPID={os.getppid()}")
    # 2. EXEC: replace this program with another one. The PID stays the same.
    os.execv(sys.executable, [sys.executable, "-c",
             "import os; print(f'[child after exec] new program, same PID={os.getpid()}'); raise SystemExit(7)"])
    # Never reached when exec succeeds.
else:
    # We are the PARENT: fork returned the child's PID.
    print(f"[parent] fork returned child PID={pid}; waiting...")
    _, status = os.waitpid(pid, 0)   # 3. WAIT: block until the child ends, and reap it
    print(f"[parent] child {pid} ended with exit code {os.waitstatus_to_exitcode(status)}")

# Supplied trace (Linux), for Windows students - labelled SUPPLIED, not my run:
#   [before fork] one process, PID=4100
#   [parent] fork returned child PID=4101; waiting...
#   [child]  fork returned 0, my PID=4101, PPID=4100
#   [child after exec] new program, same PID=4101
#   [parent] child 4101 ended with exit code 7
