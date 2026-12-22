import json
import os
import re
import shutil
import sys

SKIP = {"README.md", ".gitkeep", "LICENSE"}
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")


def fail(message):
    sys.exit(f"Error: {message}")


def no_repeats(pairs):
    found = {}
    for key, value in pairs:
        if key in found:
            raise ValueError(f"{key} is set twice")
        found[key] = value
    return found


def text(value, where):
    if isinstance(value, bool) or value is None or isinstance(value, float):
        fail(f"{where} must be a whole number, quoted text or a list")
    if isinstance(value, list):
        return "".join(text(item, where) + "\n" for item in value)
    if "\n" in str(value):
        fail(f"{where} has a line break, so write it as a list")
    return str(value)


def flatten(values, where, prefix=""):
    found = {}
    for key, value in values.items():
        if not NAME.fullmatch(key):
            fail(f"{where}: {prefix}{key} is not a usable setting name")
        if isinstance(value, dict):
            found.update(flatten(value, where, f"{prefix}{key}/"))
        else:
            found[prefix + key] = text(value, f"{where}: {prefix}{key}")
    return found


def layer(path, required=False):
    if not os.path.exists(path):
        if required:
            fail(f"{path} is missing")
        return {}
    try:
        with open(path, encoding="utf-8") as handle:
            values = json.load(handle, object_pairs_hook=no_repeats)
    except ValueError as error:
        fail(f"{path}: {error}")
    if not isinstance(values, dict):
        fail(f"{path} must hold groups of settings")
    return flatten(values, path)


def platform_of(root, device):
    try:
        with open(os.path.join(root, "device", device, "device.conf"), encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("DEVICE_PLATFORM="):
                    return line.partition("=")[2].strip().strip("'\"")
    except OSError:
        pass
    return ""


def settings(root, device):
    found = layer(os.path.join(root, "device", "common", "settings.json"), True)
    platform = platform_of(root, device)
    if platform:
        found.update(layer(os.path.join(root, "device", "platform", platform, "settings.json")))
    found.update(layer(os.path.join(root, "device", device, "settings.json"), True))
    for name in found:
        parts = name.split("/")
        for depth in range(1, len(parts)):
            if "/".join(parts[:depth]) in found:
                fail(f"{device}: {'/'.join(parts[:depth])} is both a setting and a group")
    return found


def copy_tree(source, target):
    if os.path.isdir(source):
        shutil.copytree(source, target, symlinks=True, dirs_exist_ok=True,
                        ignore=lambda folder, names: SKIP.intersection(names))


def install(root, internal, device, target):
    found = settings(root, device)
    if os.path.isdir(target):
        shutil.rmtree(target)
    os.makedirs(target)
    copy_tree(os.path.join(root, "device", device, "files"), target)
    copy_tree(os.path.join(internal, "device", device, "control"), os.path.join(target, "control"))
    for name, value in found.items():
        path = os.path.join(target, "config", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(value)


def new(root, device, like):
    folder = os.path.join(root, "device")
    values = {"board": {}}
    if like:
        layer(os.path.join(folder, like, "settings.json"), True)
        with open(os.path.join(folder, like, "settings.json"), encoding="utf-8") as handle:
            values = json.load(handle)
    values.setdefault("board", {})["name"] = device
    with open(os.path.join(folder, device, "settings.json"), "x", encoding="utf-8") as handle:
        handle.write(json.dumps(values, indent=2, ensure_ascii=False) + "\n")


def check(root):
    folder = os.path.join(root, "device")
    names = sorted(name for name in os.listdir(folder) if name != "common" and os.path.isfile(os.path.join(folder, name, "settings.json")))
    for name in sorted(name for name in os.listdir(folder) if os.path.isfile(os.path.join(folder, name, "device.conf"))):
        if name not in names:
            fail(f"device/{name}/settings.json is missing")
    for name in names:
        if settings(root, name).get("board/name") != name:
            fail(f"device/{name}/settings.json: board/name must be {name}")
    print(f"{len(names)} devices have valid settings")


def main():
    args = sys.argv[1:]
    if len(args) == 5 and args[0] == "install":
        install(*args[1:])
    elif len(args) == 4 and args[0] == "get":
        value = settings(args[1], args[2]).get(args[3])
        if value is None:
            sys.exit(1)
        print(value.rstrip("\n"))
    elif len(args) == 3 and args[0] == "list":
        for name, value in sorted(settings(args[1], args[2]).items()):
            print(f"{name:32} {' '.join(value.split(chr(10))).strip()}")
    elif len(args) == 4 and args[0] == "new":
        new(*args[1:])
    elif len(args) == 2 and args[0] == "check":
        check(args[1])
    else:
        sys.exit("Usage: devicetree.py install ROOT INTERNAL DEVICE OUT | get ROOT DEVICE GROUP/KEY | list ROOT DEVICE | new ROOT DEVICE LIKE | check ROOT")


if __name__ == "__main__":
    main()
