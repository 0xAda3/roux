import re
import shutil
import subprocess
import sys
import threading

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
BUILDING = re.compile(r">>> Building (\S+ .*\))")
BUILT = re.compile(r">>> Built (\S+) in (\S+)")
PHASE = re.compile(r">>> Phase: \S+ \| (.+)")
DOWNLOADING = re.compile(r"(Downloading .+: .+) \|")
HIDDEN = re.compile(r">>> Package log: .+|(?:Downloaded|Stopped downloading) .+")


class Board:

    def __init__(self):
        self.live = sys.stdout.isatty()
        self.lock = threading.Lock()
        self.rows, self.readers = {}, {}
        self.footer, self.drawn = "", 0

    def start(self, name, command, env):
        if not self.live:
            return subprocess.Popen(command, env=env)
        process = subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        self.readers[name] = threading.Thread(target=self.read, args=(name, process.stdout), daemon=True)
        self.readers[name].start()
        return process

    def finish(self, name):
        if name in self.readers:
            self.readers.pop(name).join(2)
        self.show(drop=name)

    def say(self, line):
        if self.live:
            self.footer = line
            self.show()
        else:
            print(line, flush=True)

    def close(self):
        self.footer = ""
        self.show()

    def read(self, name, stream):
        for line in stream:
            line = line.rstrip("\n")
            plain = ANSI.sub("", line)
            building, built = BUILDING.fullmatch(plain), BUILT.fullmatch(plain)
            step = PHASE.fullmatch(plain) or DOWNLOADING.fullmatch(plain)
            title = self.rows.get(name, (name, ""))[0]
            if building:
                self.show(row=(name, (building[1], "")))
            elif step:
                self.show(row=(name, (title, step[1])))
            elif built:
                self.show(f"\033[1;32m✓\033[0m Built {title.split(' (')[0]} in {built[2]}", drop=name)
            elif not HIDDEN.fullmatch(plain):
                self.show(line)

    def show(self, line=None, row=None, drop=None):
        if not self.live:
            return
        with self.lock:
            if row:
                self.rows[row[0]] = row[1]
            self.rows.pop(drop, None)
            width = shutil.get_terminal_size().columns - 1
            out = f"\033[{self.drawn}A\r\033[J" if self.drawn else ""
            out += f"{line}\n" if line is not None else ""
            rows = [f">>> Building {title}" + (f" · {step}" if step else "") for title, step in self.rows.values()]
            rows += [self.footer] if self.footer else []
            out += "".join(f"{text[:width]}\n" for text in rows)
            self.drawn = len(rows)
            sys.stdout.write(out)
            sys.stdout.flush()
