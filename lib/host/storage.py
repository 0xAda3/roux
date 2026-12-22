"""Say when Roux's folders are on slow storage, and where a faster place is."""
import glob
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import machine

GIB = 1024 ** 3
ROOM = 60 * GIB
SLOW_MS = 10
NETWORK = {"nfs", "nfs4", "cifs", "smb3", "9p", "fuse.sshfs", "ceph", "glusterfs", "davfs"}
LOCAL = {"ext4", "xfs", "btrfs", "f2fs", "bcachefs", "ext3", "zfs"}
FOLDERS = (("ROUX_OUT_ROOT", "build output"), ("TMPDIR", "temporary files"), ("ROUX_CCACHE_DIR", "compiler cache"),
           ("ROUX_SOURCES", "sources"), ("ROUX_WORKSPACE", "workspace"))


def mounts():
    found = []
    with open("/proc/self/mountinfo", encoding="utf-8") as handle:
        for line in handle:
            left, _, right = line.partition(" - ")
            kind, source = right.split()[:2]
            found.append((left.split()[4].replace("\\040", " "), kind, source))
    return found


def mount_of(path):
    path = os.path.realpath(path)
    return max((one for one in mounts() if path == one[0] or path.startswith(one[0].rstrip("/") + "/")), key=lambda one: len(one[0]))


def disks(kind, source):
    names = [os.path.basename(os.path.realpath(source))]
    if kind == "btrfs":
        for folder in glob.glob("/sys/fs/btrfs/*/devices"):
            if names[0] in os.listdir(folder):
                names = os.listdir(folder)
    found = set()
    while names:
        name = names.pop()
        parts = os.listdir(f"/sys/class/block/{name}/slaves") if os.path.isdir(f"/sys/class/block/{name}/slaves") else []
        if parts:
            names += parts
            continue
        real = os.path.realpath(f"/sys/class/block/{name}")
        if os.path.exists(os.path.join(real, "partition")):
            real = os.path.dirname(real)
        if os.path.exists(os.path.join(real, "queue/rotational")):
            found.add(real)
    return sorted(found)


def spins(disk):
    if machine.detect()[0] not in ("", "container"):
        return False
    with open(os.path.join(disk, "queue/rotational"), encoding="utf-8") as handle:
        return handle.read().strip() == "1"


def model(disk):
    try:
        with open(os.path.join(disk, "device/model"), encoding="utf-8") as handle:
            return f"{handle.read().strip()} ({os.path.basename(disk)})"
    except OSError:
        return os.path.basename(disk)


def save_time(path):
    try:
        with tempfile.TemporaryDirectory(prefix=".roux-speed-", dir=path) as work:
            began, count = time.monotonic(), 0
            while count < 32 and time.monotonic() - began < 1:
                with open(os.path.join(work, str(count)), "wb") as handle:
                    handle.write(b"\0" * 4096)
                    handle.flush()
                    os.fsync(handle.fileno())
                count += 1
            return (time.monotonic() - began) * 1000 / count
    except OSError:
        return 0


def why_slow(path):
    place, kind, source = mount_of(path)
    if kind in ("9p", "drvfs") and place.startswith("/mnt/") and machine.detect()[0].startswith("wsl"):
        return "a Windows drive, which is slow to use from Linux"
    if kind in NETWORK:
        return "network storage"
    turning = [disk for disk in disks(kind, source) if spins(disk)]
    if turning:
        return f"a hard drive, {model(turning[0])}"
    if any("/usb" in disk for disk in disks(kind, source)):
        return "a USB drive"
    taken = save_time(path)
    return f"a slow drive, which takes {taken:.0f} ms to save a small file" if taken > SLOW_MS else ""


def faster():
    found = {}
    for place, kind, source in mounts():
        if kind not in LOCAL or place.startswith(("/boot", "/run", "/var/lib", "/sysroot")):
            continue
        used = disks(kind, source)
        if not used or any(spins(disk) or "/usb" in disk for disk in used):
            continue
        free = shutil.disk_usage(place).free
        if free > ROOM:
            found.setdefault(source, (free, place))
    return max(found.values(), default=None)


def report():
    slow = {}
    for key, label in FOLDERS:
        path = os.environ.get(key)
        while path and not os.path.isdir(path):
            path = os.path.dirname(path)
        if path:
            reason = slow_at(path)
            if reason:
                slow.setdefault(reason, []).append(label)
    if not slow:
        return "", ""
    where = "; ".join(f"{', '.join(labels)} on {reason}" for reason, labels in slow.items())
    better = faster()
    if better:
        advice = (f"{better[1]} is faster and has {better[0] // GIB} GiB free. Move the build output, temporary files and compiler cache there "
                  "in Settings > All settings > Storage folders")
    else:
        advice = ("No faster drive with 60 GiB free is mounted. If you add one, move the build output, temporary files and compiler cache to it in "
                  "Settings > All settings > Storage folders")
    return where, advice


SEEN = {}


def slow_at(path):
    device = os.stat(path).st_dev
    if device not in SEEN:
        SEEN[device] = why_slow(path)
    return SEEN[device]


if __name__ == "__main__":
    text, tip = report()
    if text:
        print(f"Slow storage: {text}.\nBuilds take longer here. {tip}.")
    else:
        print("Roux's folders are on fast storage")
    sys.exit(0)
