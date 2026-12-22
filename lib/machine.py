"""Say when Roux is inside Windows, a virtual machine or a container, and what that changes."""
import os
from pathlib import Path
import shlex

MACHINES = (("virtualbox", "VirtualBox"), ("innotek", "VirtualBox"), ("vmware", "VMware"), ("parallels", "Parallels"),
            ("apple virtualization", "Apple Virtualization"), ("virtual machine", "Hyper-V"), ("xen", "Xen"),
            ("bochs", "QEMU"), ("qemu", "QEMU"), ("kvm", "KVM"))
SHARE = "Give it as many processors and as much memory as you can spare, because Roux only sees what it is given."
MESSAGES = {
    "wsl2": ("Windows Subsystem for Linux 2",
             "Hello, Windows! Keep Roux inside the Linux file system, such as your home folder, because folders under /mnt are much slower. "
             "WSL uses only part of the computer's memory unless .wslconfig says otherwise. Flash cards from Windows, using the finished image."),
    "wsl1": ("Windows Subsystem for Linux 1",
             "Hello, Windows! WSL 1 has no real Linux kernel, so images will not build. In PowerShell, run wsl --set-version with your "
             "distribution's name and 2."),
    "chromebook": ("Linux on a Chromebook", "A small machine for a big build. Check the Linux disk size in the ChromeOS settings before the first image."),
    "container": ("a container", "A box within a box. Keep the workspace on a mounted volume, or it goes when the container does. "
                                 "Flashing cards needs the card reader passed through."),
    "vm": ("a virtual machine", "A computer within a computer. " + SHARE + " Flashing cards needs the card reader passed through."),
}


def text(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def detect(root="/"):
    root = Path(root)
    release = text(root / "proc/sys/kernel/osrelease")
    if "microsoft" in release.lower():
        return ("wsl2" if "microsoft-standard" in release or "WSL2" in release else "wsl1"), ""
    if (root / "dev/.cros_milestone").exists():
        return "chromebook", ""
    for path, name in (("run/.containerenv", "Podman"), (".dockerenv", "Docker")):
        if (root / path).exists():
            return "container", name
    kind = text(root / "run/systemd/container")
    if kind:
        return "container", kind
    board = " ".join(text(root / "sys/class/dmi/id" / name) for name in ("sys_vendor", "product_name")).lower()
    for mark, name in MACHINES:
        if mark in board:
            return "vm", name
    if any(line.startswith("flags") and " hypervisor" in line for line in text(root / "proc/cpuinfo").splitlines()):
        return "vm", ""
    return "", ""


def describe(root="/"):
    kind, name = detect(root)
    if not kind:
        return "", ""
    label, advice = MESSAGES[kind]
    return f"{label} ({name})" if name else label, advice


def fedora(path=None):
    path = path or os.environ.get("ROUX_OS_RELEASE") or "/etc/os-release"
    values = dict(line.split("=", 1) for line in text(path).splitlines() if "=" in line and not line.startswith("#"))
    values = {key: " ".join(shlex.split(value)) for key, value in values.items()}
    return f"Fedora Linux {values.get('VERSION_ID', '')}".rstrip() if values.get("ID") == "fedora" else ""


def greeting(root="/", release=None):
    system, kind = fedora(release), detect(root)[0]
    where, note = describe(root)
    if system and kind == "vm":
        return (f"{system} in {where}: great choice, but a virtual machine is limiting its ultimate power!\n"
                f"Set it free on real hardware one day. Until then: {note}")
    parts = []
    if system:
        parts.append(f"{system}: you have reached enlightenment.\n"
                     "Roux is developed on Fedora, so you are walking the same path we do. May your builds be green and your hat stay on.")
    if where:
        parts.append(f"Roux is running in {where}.\n{note}")
    return "\n\n".join(parts)


if __name__ == "__main__":
    print(greeting())
