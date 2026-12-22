"""One pool of compile jobs that every package draws from, so jobs one package leaves free go to the others."""
import fcntl
import os
import re
import struct
import subprocess
import termios
import time

from memory import available_mib, budget, reserve_mib


def supported():
    """Named job pools came with GNU Make 4.4."""
    try:
        text = subprocess.run(["make", "--version"], capture_output=True, text=True, check=False).stdout
    except OSError:
        return False
    found = re.match(r"GNU Make (\d+)\.(\d+)", text)
    return bool(found) and (int(found.group(1)), int(found.group(2))) >= (4, 4)


class Pool:
    """Each running package has one job of its own, and make, Ninja and GCC take any others from here as they need them."""

    def __init__(self, size):
        self.size, self.held, self.owed, self.checked = size, 0, 0, 0.0
        self.path = os.path.join(os.environ["TMPDIR"], f"jobs.{os.getpid()}")
        if os.path.exists(self.path):
            os.remove(self.path)
        os.mkfifo(self.path, 0o600)
        self.fd = os.open(self.path, os.O_RDWR | os.O_NONBLOCK)
        self.give(size)

    def give(self, count):
        if count > 0:
            os.write(self.fd, b"+" * count)

    def take(self, count):
        try:
            return len(os.read(self.fd, count)) if count > 0 else 0
        except BlockingIOError:
            return 0

    def spare(self):
        return struct.unpack("i", fcntl.ioctl(self.fd, termios.FIONREAD, b"\0" * 4))[0]

    def started(self):
        self.owed += 1
        self.balance()

    def finished(self):
        if self.owed:
            self.owed -= 1
        else:
            self.give(1)

    def refill(self):
        """A program that was killed cannot give its jobs back, so start again whenever nothing is running."""
        self.take(self.size * 2)
        self.held = self.owed = 0
        self.give(self.size)

    def balance(self):
        self.owed -= self.take(self.owed)
        if time.monotonic() - self.checked < 1:
            return
        self.checked = time.monotonic()
        # Only as many jobs are on offer as there is free memory for.
        room = max(0, (available_mib() - reserve_mib()) // budget("ROUX_MEMORY_PER_JOB_MIB", 1536))
        spare = self.spare()
        if spare > room:
            self.held += self.take(spare - room)
        elif self.held:
            count = min(self.held, room - spare)
            self.held -= count
            self.give(count)

    def close(self):
        os.close(self.fd)
        try:
            os.remove(self.path)
        except OSError:
            pass
