import os
import re
import subprocess
import sys

ALWAYS = ("libc.so.6", "libm.so.6", "libgcc_s.so.1", "libatomic.so.1")


def read(readelf, path):
    result = subprocess.run([readelf, "-W", "-d", "--dyn-syms", path], capture_output=True, text=True)
    needed = re.findall(r"\(NEEDED\).*\[(.*?)\]", result.stdout)
    defined, wanted = set(), set()
    for line in result.stdout.splitlines():
        field = line.split()
        if len(field) < 8 or not field[0][:-1].isdigit():
            continue
        name = field[7].split("@")[0]
        if field[6] != "UND":
            defined.add(name)
        elif field[4] != "WEAK":
            wanted.add(name)
    return needed, defined, wanted


def main():
    if len(sys.argv) < 4:
        sys.exit("Usage: symbols.py READELF LIBRARY FOLDER...")
    readelf, library, folders = sys.argv[1], sys.argv[2], sys.argv[3:]
    needed, provided, wanted = read(readelf, library)
    queue, seen = list(needed) + list(ALWAYS), set()
    while queue:
        name = queue.pop()
        if name in seen:
            continue
        seen.add(name)
        path = next((os.path.join(folder, name) for folder in folders if os.path.exists(os.path.join(folder, name))), None)
        if path is None:
            if name in needed:
                print(f"  {name} is needed but was not found")
                return 0
            continue
        more, defined, _ = read(readelf, path)
        provided |= defined
        queue += more
    missing = sorted(wanted - provided)
    for name in missing[:8]:
        print(f"  {name}")
    if len(missing) > 8:
        print(f"  and {len(missing) - 8} more")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
