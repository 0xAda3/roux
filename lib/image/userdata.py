"""Ship data once when both the system and the card need it."""
import filecmp
import glob
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def files(top):
    for folder, _, names in os.walk(top):
        for name in names:
            path = os.path.join(folder, name)
            if os.path.isfile(path) and not os.path.islink(path):
                yield os.path.relpath(path, top)


def folders():
    with open(os.path.join(ROOT, "config/userdata.list"), encoding="utf-8") as handle:
        for line in handle:
            source, bar, target = line.split("#", 1)[0].partition("|")
            if bar:
                yield source.strip(), target.strip()


def fill(init, system, built):
    """Bring the card's copies up to date with the packages this release builds."""
    for source, target in folders():
        target = os.path.join(init, target)
        places = [os.path.join(system, source), *sorted(glob.glob(os.path.join(built, "*/platform/*/pkg/*/opt/muos", source)))]
        found = next((place for place in places if os.path.isdir(place)), None)
        if found and os.path.isdir(target):
            for name in files(found):
                os.makedirs(os.path.dirname(os.path.join(target, name)), exist_ok=True)
                shutil.copy2(os.path.join(found, name), os.path.join(target, name))


def share(init, system, listing):
    """Leave out what the system already holds, and list it for the first boot to copy."""
    sizes = {}
    for name in files(os.path.join(system, "share")):
        sizes.setdefault(os.path.getsize(os.path.join(system, "share", name)), []).append(name)
    lines, saved = [], 0
    for name in sorted(files(init)):
        path = os.path.join(init, name)
        size = os.path.getsize(path)
        match = next((one for one in sorted(sizes.get(size, [])) if size and "\t" not in one + name and
                      filecmp.cmp(path, os.path.join(system, "share", one), shallow=False)), None)
        if match:
            lines.append(f"{match}\t{name}\n")
            saved += size
            os.unlink(path)
    with open(listing, "w", encoding="utf-8") as handle:
        handle.writelines(lines)
    print(f"\t- Shared {len(lines)} user data files with the system ({saved >> 20} MiB)")


if __name__ == "__main__":
    {"fill": fill, "share": share}[sys.argv[1]](*sys.argv[2:])
