import json
import os


def read_conf(path):
    values = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                values[key] = value.strip("'\"")
    return values


def confs(root, kind):
    folder = os.path.join(root, "device", "platform") if kind == "platform" else os.path.join(root, "device")
    if not os.path.isdir(folder):
        return {}
    return {name: read_conf(os.path.join(folder, name, kind + ".conf")) for name in sorted(os.listdir(folder))
            if os.path.isfile(os.path.join(folder, name, kind + ".conf"))}


def rootfs_partition(root, name):
    try:
        with open(os.path.join(root, "device", name, "base", "layout.json"), encoding="utf-8") as handle:
            return str(json.load(handle).get("rootfs", ""))
    except (OSError, ValueError):
        return ""


def devices(root):
    platforms = confs(root, "platform")
    found = [{"platform": values["DEVICE_PLATFORM"], "device": name.upper(), "partition": rootfs_partition(root, name),
              "vulkan": {**platforms.get(values["DEVICE_PLATFORM"], {}), **values}.get("PLATFORM_VULKAN", "unknown")}
             for name, values in confs(root, "device").items() if values.get("DEVICE_PLATFORM")]
    return sorted(found, key=lambda entry: (entry["platform"], entry["device"]))


def chips(root):
    return {name: values.get("PLATFORM_CHIP", name) for name, values in confs(root, "platform").items()}
