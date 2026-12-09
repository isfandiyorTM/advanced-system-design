"""P02 child process.

Started by parent.py. It:
1. prints its own process ID (PID) and its parent's ID (PPID),
2. does a short calculation (user mode only, no system call needed),
3. waits for Enter (the process is BLOCKED while it waits for input),
4. saves synthetic lab values to output/child-result.txt (a file request to the OS),
5. exits with EXIT_CODE, which the parent receives.
"""

import os
import platform
import sys
from datetime import datetime
from pathlib import Path

EXIT_CODE = 0          # demonstration exit code; P02 experiment: change to 0
ITERATIONS = 2_000_000  # size of the short calculation

OUTPUT_FILE = Path(__file__).resolve().parent.parent / "output" / "child-result.txt"


def short_calculation(n: int) -> int:
    """Pure calculation: it runs on the CPU in user mode, using working memory only."""
    total = 0
    for i in range(n):
        total += i % 7
    return total


def main() -> int:
    print(f"[child]  PID={os.getpid()}  PPID={os.getppid()}  platform={platform.system()}")

    total = short_calculation(ITERATIONS)
    print(f"[child]  calculation finished: {ITERATIONS} iterations, total={total}")

    # input() asks the OS for a line from the terminal. Until it arrives the
    # child cannot continue: it is BLOCKED, waiting for an event.
    input("[child]  waiting - inspect my PID now, then press Enter to finish... ")

    # Writing a file goes: Python -> OS file interface -> kernel/filesystem.
    OUTPUT_FILE.parent.mkdir(exist_ok=True)
    with OUTPUT_FILE.open("w", encoding="utf-8") as f:   # 'with' closes the file handle
        f.write("P02 synthetic lab values (not a booking)\n")
        f.write(f"time={datetime.now().isoformat(timespec='seconds')}\n")
        f.write(f"pid={os.getpid()}\n")
        f.write(f"ppid={os.getppid()}\n")
        f.write(f"platform={platform.system()} {platform.release()}\n")
        f.write(f"iterations={ITERATIONS}\n")
        f.write(f"total={total}\n")
        f.write(f"requested_exit_code={EXIT_CODE}\n")
    print(f"[child]  saved {OUTPUT_FILE}")
    print(f"[child]  exiting with code {EXIT_CODE}")
    return EXIT_CODE


if __name__ == "__main__":
    sys.exit(main())
