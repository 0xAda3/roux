#!/usr/bin/env python3
"""Recipe sources: the local cache, upstream reachability and drift, and archive content hashes.

A content hash covers the paths, executable bits, link targets and file contents inside an archive, in path
order, and nothing else. It stays the same when a forge recompresses or re-tars an archive, so a download whose
bytes changed but whose files did not can still be accepted.
"""

import collections
import concurrent.futures
import functools
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.parse
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import recipe
import unpack

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TREE_INDEX = os.path.join(ROOT, "packages", "sources.tree")
REACH_TTL = 24 * 60 * 60
STARTUP_CHECKS = 60
CHUNK = 1 << 20


def count(number, word):
    return f"{number} {word}" if number == 1 else f"{number} {word}s"


def say(text):
    print(text, flush=True)


def progress(label, done, total, note=""):
    say(f"{label} {done}/{total} {100.0 * done / max(total, 1):5.1f}% |{' ' + note if note else ''}")


def amount(size):
    if size < 10**6:
        return f"{max(1, round(size / 1000))} kB"
    return f"{size / 10**6:.1f} MB" if size < 10**7 else f"{size // 10**6} MB"


def lasted(seconds):
    seconds = max(1, round(seconds))
    return f"{seconds // 60} min {seconds % 60} s" if seconds >= 60 else f"{seconds} s"


def stoppable():
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, lambda given, _: sys.exit(128 + given))


def overall(done, total, kind, now):
    if not sys.stdout.isatty():
        say(f">>> Progress: {done} of {total} {kind}, {now}")


def live(text):
    if sys.stdout.isatty():
        print(f"\r\033[K{text[:shutil.get_terminal_size().columns - 1]}", end="", flush=True)
    else:
        say(f"{text} |")


def all_sources():
    found, problems = {}, []
    for folder, _, names in os.walk(os.path.join(ROOT, "packages/recipes")):
        for name in sorted(names):
            if not name.endswith((".roux", ".json")):
                continue
            path = os.path.join(folder, name)
            try:
                entries = recipe.recipe_sources(path)
            except (recipe.RecipeError, ValueError, OSError, KeyError) as error:
                problems.append(f"{os.path.relpath(path, ROOT)}: {error}")
                continue
            for owner, url, file, sha256, mirror in entries:
                entry = found.setdefault(file, {"file": file, "url": url, "sha256": sha256, "mirror": mirror, "recipes": []})
                entry["recipes"].append(owner)
    return sorted(found.values(), key=lambda e: e["file"]), problems


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def strip_top(entries):
    tops = {path.split("/", 1)[0] for path, _ in entries}
    if len(tops) == 1 and all("/" in path for path, _ in entries):
        return [(path.split("/", 1)[1], line) for path, line in entries]
    return entries


def tree_sha256(path):
    entries = []
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                for info in archive.infolist():
                    if info.is_dir():
                        continue
                    executable = "x" if (info.external_attr >> 16) & 0o111 else "-"
                    digest = hashlib.sha256(archive.read(info)).hexdigest()
                    entries.append((info.filename.rstrip("/"), f"f {executable} {digest}"))
        else:
            with unpack.open_tar(path) as archive:
                for member in archive:
                    name = member.name.lstrip("./").rstrip("/")
                    if not name or member.isdir():
                        continue
                    if member.issym():
                        entries.append((name, f"l {member.linkname}"))
                        continue
                    if not (member.isfile() or member.islnk()):
                        continue
                    handle = archive.extractfile(member)
                    digest = hashlib.sha256()
                    for block in iter(lambda: handle.read(CHUNK), b""):
                        digest.update(block)
                    executable = "x" if member.mode & 0o111 else "-"
                    entries.append((name, f"f {executable} {digest.hexdigest()}"))
    except (tarfile.TarError, zipfile.BadZipFile, EOFError, OSError, ValueError):
        return None
    if not entries:
        return None
    digest = hashlib.sha256()
    for name, line in sorted(strip_top(entries)):
        digest.update(f"{line} {name}\n".encode("utf-8", "surrogateescape"))
    return digest.hexdigest()


def read_index():
    index = {}
    try:
        with open(TREE_INDEX, encoding="utf-8") as handle:
            for line in handle:
                fields = line.split()
                if len(fields) == 3 and not line.startswith("#"):
                    index[fields[0]] = fields[1]
    except FileNotFoundError:
        pass
    return index


def load_state(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (FileNotFoundError, ValueError):
        return {}


def save_state(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=0, sort_keys=True)
    os.replace(temporary, path)


@functools.lru_cache(maxsize=None)
def curl():
    own = os.path.join(os.environ.get("ROUX_HOST") or "/", "bin/curl")
    if os.environ.get("ROUX_CURL") or not os.environ.get("ROUX_HOST") or not os.access(own, os.X_OK):
        return os.environ.get("ROUX_CURL") or "curl"
    return own if subprocess.run([own, "--version"], capture_output=True).returncode == 0 else "curl"


def reachable(url):
    common = [curl(), "--silent", "--show-error", "--fail", "--location", "--max-redirs", "10", "--proto", "=https", "--proto-redir", "=https",
              "--connect-timeout", "15", "--max-time", "45", "--retry", "2", "--retry-delay", "3", "-o", os.devnull]
    try:
        head = subprocess.run(common + ["--head", url], capture_output=True, text=True, timeout=120)
        if head.returncode == 0:
            return True, "reachable"
        ranged = subprocess.run(common + ["--range", "0-0", "--max-filesize", "1", url], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as error:
        return False, str(error)
    if ranged.returncode in (0, 63):
        return True, "reachable"
    reason = (ranged.stderr or head.stderr).strip().splitlines()
    return False, reason[-1].replace("curl: ", "") if reason else f"curl exit {ranged.returncode}"


def downloads(entry):
    ok, reason = reachable(entry["url"])
    return (True, reason) if not ok and entry["mirror"] and reachable(entry["mirror"])[0] else (ok, reason)


def transfer(command, url, target, name):
    site = urllib.parse.urlsplit(url).hostname
    began = moved = shown = time.monotonic()
    heads, got, told, seen = b"", 0, False, collections.deque(maxlen=6)
    with subprocess.Popen([*command, "--dump-header", "-", "-o", target, url], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, bufsize=0) as process:
        os.set_blocking(process.stdout.fileno(), False)
        try:
            while True:
                try:
                    process.wait(0.2)
                    break
                except subprocess.TimeoutExpired:
                    heads += process.stdout.read() or b""
                now, size = time.monotonic(), os.path.getsize(target) if os.path.exists(target) else 0
                if size != got:
                    if now - moved >= 5 or size < got or not seen:
                        seen.clear()
                        seen.append((now, size))
                    got, moved = size, now
                if not name or now - shown < 1:
                    continue
                shown, told = now, True
                if seen and now > seen[-1][0]:
                    seen.append((now, got))
                length = re.findall(rb"(?im)^content-length: *(\d+)", heads[heads.rfind(b"HTTP/"):])
                total = int(length[-1]) if length else 0
                rate = (got - seen[0][1]) / (now - seen[0][0]) if len(seen) > 1 else 0
                line = f"Downloading {name}: " + amount(got) + (f" of {amount(total)}" if total else "")
                if not got:
                    line = f"Downloading {name}: waiting for {site}, {lasted(now - began)}"
                elif now - moved >= 5:
                    line += f", nothing from {site} for {lasted(now - moved)}"
                elif rate:
                    line += f", {amount(rate)}/s"
                    line += f", {lasted((total - got) / rate)} left" if total > got and len(seen) > 3 else ""
                live(line + (f", {min(100, 100 * got // total)}%" if total and got else ""))
        finally:
            if process.poll() is None:
                process.kill()
            if told and sys.stdout.isatty():
                print("\r\033[K", end="", flush=True)
        reason = process.stderr.read().decode("utf-8", "replace").strip().splitlines()
    if told:
        say(f"Stopped downloading {name}" if process.returncode else
            f"Downloaded {name}, {amount(os.path.getsize(target))} in {lasted(time.monotonic() - began)}")
    if process.returncode:
        return reason[-1] if reason else f"curl exit {process.returncode}"
    return ""


def download(url, target, name="", retries=5):
    command = [curl(), "--silent", "--show-error", "--fail", "--location", "--max-redirs", "10", "--proto", "=https", "--proto-redir", "=https",
               "--retry", str(retries), "--connect-timeout", "20", "--speed-limit", "1024", "--speed-time", "60"]
    return transfer(command, url, target, name)


def git_archive(url, target):
    """Packs one commit or tag with git, for when a site's own archive cannot be used. GitHub's comes out byte for byte the same."""
    found = re.fullmatch(r"https://codeload\.(github\.com)/([^/]+/([^/]+))/tar\.gz/(.+)", url) or \
        re.fullmatch(r"https://(github\.com|codeberg\.org)/([^/]+/([^/]+))/archive/(.+)\.tar\.gz", url) or \
        re.fullmatch(r"https://([^/]+)/(.+/([^/]+))/-/archive/([^/]+)/[^/]+", url)
    if not found:
        return False
    host, project, name, ref = found.groups()
    short = re.sub(r"^refs/(tags|heads)/", "", ref)
    label = re.sub(r"^v(?=\d)", "", short).replace("/", "-")
    say(f"The archive from {host} cannot be used, so Roux fetches {project} at {short[:12] if re.fullmatch('[0-9a-f]{40}', short) else short} with git")
    environ = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    with tempfile.TemporaryDirectory(dir=os.path.dirname(target), prefix=".git.") as work:
        git = ["git", "-C", work]
        for command in (["init", "-q"], ["fetch", "--progress", "--depth", "1", "--no-tags", f"https://{host}/{project}", ref]):
            if subprocess.run(git + command, env=environ).returncode:
                return False
        with open(target, "wb") as out:
            packed = subprocess.Popen(git + ["archive", "--format=tar", f"--prefix={name}-{label}/", "FETCH_HEAD"], stdout=subprocess.PIPE)
            squeezed = subprocess.run(["gzip", "-n"], stdin=packed.stdout, stdout=out)
            packed.stdout.close()
        return packed.wait() == 0 and squeezed.returncode == 0


def cache_state(entry, sources, verified):
    path = os.path.join(sources, entry["file"])
    try:
        info = os.stat(path)
    except FileNotFoundError:
        return "missing"
    stamp = [info.st_size, info.st_mtime_ns, entry["sha256"]]
    if verified.get(entry["file"]) == stamp:
        return "ok"
    if file_sha256(path) == entry["sha256"]:
        verified[entry["file"]] = stamp
        return "ok"
    return "stale"


def status(sources, state_dir, summary_path, check_reach, most=0):
    entries, problems = all_sources()
    verified_path = os.path.join(state_dir, "sources-verified.json")
    reach_path = os.path.join(state_dir, "sources-reach.json")
    verified, reach = load_state(verified_path), load_state(reach_path)
    say(f"Checking {len(entries)} source files named by the recipes")
    counts, missing, stale = {"ok": 0, "missing": 0, "stale": 0}, [], []
    for number, entry in enumerate(entries, 1):
        state = cache_state(entry, sources, verified)
        counts[state] += 1
        (missing if state == "missing" else stale if state == "stale" else []).append(entry)
        if number % 50 == 0 or number == len(entries):
            progress("Cached sources", number, len(entries))
    save_state(verified_path, verified)

    unreachable, offline = [], False
    wanted = missing + stale
    if check_reach and wanted and not shutil.which(curl()):
        say("curl is not installed yet, so downloads were not checked")
        check_reach = False
    if check_reach and wanted:
        now = time.time()
        fresh = [e for e in wanted if reach.get(e["url"], [0, ""])[1] == "reachable" and now - reach[e["url"]][0] < REACH_TTL]
        to_check = [e for e in wanted if e not in fresh]
        if most and len(to_check) > most:
            say(f"./roux check-sources checks that all {len(to_check)} still download, in a minute or two")
            to_check = []
        if to_check:
            say(f"Checking that {count(len(to_check), 'source')} still download upstream")
        done = 0
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            for entry, (ok, reason) in zip(to_check, pool.map(downloads, to_check)):
                done += 1
                reach[entry["url"]] = [now, "reachable" if ok else reason]
                if not ok:
                    unreachable.append((entry, reason))
                    say(f"  ✗ {entry['file']}: {reason}")
                if done % 20 == 0 or done == len(to_check):
                    progress("Upstream", done, len(to_check))
        save_state(reach_path, reach)
        resolved = sum(1 for _, reason in unreachable if "resolve host" in reason or "connect" in reason.lower())
        offline = bool(to_check) and resolved == len(to_check)

    lines = [f"Sources: {counts['ok']} of {len(entries)} are downloaded and match their recipes."]
    if missing:
        size_note = "They download when a build first needs them, or all at once with ./roux fetch-all."
        lines.append(f"{len(missing)} still to download. {size_note}")
    if stale:
        verb = "no longer matches its recipe" if len(stale) == 1 else "no longer match their recipes"
        lines.append(f"{count(len(stale), 'cached file')} {verb} and will download again:")
        lines += [f"  - {e['file']} ({', '.join(sorted(set(e['recipes'])))})" for e in stale[:15]]
    if offline:
        lines.append("Upstream could not be reached, so downloads were not checked. Check the network connection.")
    elif unreachable:
        lines.append(f"{count(len(unreachable), 'source')} cannot be downloaded from upstream right now:")
        lines += [f"  - {e['file']} ({', '.join(sorted(set(e['recipes'])))}): {r}" for e, r in unreachable[:20]]
        if len(unreachable) > 20:
            lines.append(f"  - and {len(unreachable) - 20} more, listed in the log")
    for problem in problems:
        lines.append(f"Recipe problem: {problem}")
    with open(summary_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    for line in lines:
        say(line)
    return 1 if (unreachable and not offline) or problems else 0


def upstream(sources, names):
    entries, problems = all_sources()
    if names:
        entries = [e for e in entries if set(e["recipes"]) & set(names)]
    index = read_index()
    say(f"Downloading {len(entries)} sources from upstream to compare with the recipes")
    results = {"match": [], "repacked": [], "changed": [], "failed": []}

    def check(entry):
        with tempfile.TemporaryDirectory(dir=sources) as folder:
            target = os.path.join(folder, "archive")
            failure = download(entry["url"], target)
            if failure:
                return "failed", failure.replace("curl: ", "")
            got = file_sha256(target)
            if got == entry["sha256"]:
                return "match", got
            expected_tree = index.get(entry["sha256"])
            cached = os.path.join(sources, entry["file"])
            if not expected_tree and os.path.exists(cached) and file_sha256(cached) == entry["sha256"]:
                expected_tree = tree_sha256(cached)
            got_tree = tree_sha256(target)
            if expected_tree and got_tree == expected_tree:
                return "repacked", got
            return "changed", got

    done = 0
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for entry, (kind, detail) in zip(entries, pool.map(check, entries)):
            done += 1
            results[kind].append((entry, detail))
            if kind != "match":
                say(f"  {kind}: {entry['file']} ({', '.join(sorted(set(entry['recipes'])))}): {detail}")
            if done % 10 == 0 or done == len(entries):
                progress("Upstream", done, len(entries))
    say(f"{len(results['match'])} match, {len(results['repacked'])} repacked with the same files (accepted), "
        f"{len(results['changed'])} changed contents, {len(results['failed'])} failed to download")
    for problem in problems:
        say(f"Recipe problem: {problem}")
    return 1 if results["changed"] or results["failed"] or problems else 0


def source_hosts():
    entries, _ = all_sources()
    hosts = {}
    for entry in entries:
        parts = urllib.parse.urlsplit(entry["url"])
        if parts.hostname:
            secure = parts.scheme == "https"
            port = parts.port or (443 if secure else 80)
            known = hosts.setdefault(parts.hostname, {"port": port, "secure": secure, "recipes": set(), "mirrors": []})
            if secure and not known["secure"]:
                known.update(port=port, secure=True)
            known["recipes"].update(entry["recipes"])
            known["mirrors"].append(urllib.parse.urlsplit(entry["mirror"]).hostname)
    return hosts


def host_online(host, port, secure, context=None):
    try:
        with socket.create_connection((host, port), timeout=6) as connection:
            if secure:
                with context.wrap_socket(connection, server_hostname=host):
                    pass
        return None
    except OSError as error:
        return getattr(error, "strerror", None) or str(error) or type(error).__name__


def hosts(state_dir, summary_path):
    found = source_hosts()
    listing = os.path.join(state_dir, "source-hosts.list")
    os.makedirs(state_dir, exist_ok=True)
    with open(listing, "w", encoding="utf-8") as handle:
        for host, info in sorted(found.items()):
            handle.write(f"{host} {info['port']} {'https' if info['secure'] else 'http'} {len(info['recipes'])}\n")
    say(f"Checking {len(found)} hosts that serve the recipe sources")
    import ssl
    failed, done = [], 0
    context = ssl.create_default_context()
    with concurrent.futures.ThreadPoolExecutor(min(64, max(1, len(found)))) as pool:
        checks = pool.map(lambda h: host_online(h, found[h]["port"], found[h]["secure"], context), found)
        for host, problem in zip(found, checks):
            done += 1
            if problem:
                failed.append((host, problem))
                say(f"  ✗ {host}: {problem}")
            if done % 10 == 0 or done == len(found):
                progress("Hosts", done, len(found))
    spare = {host: sorted(set(found[host]["mirrors"])) for host, _ in failed
             if all(found[host]["mirrors"]) and not any(host_online(name, 443, True, context) for name in set(found[host]["mirrors"]))}
    lines = [f"Source hosts: {len(found) - len(failed)} of {len(found)} online."]
    if failed and len(failed) == len(found):
        lines = [f"Source hosts: none of {len(found)} answered. Check the network connection."]
    else:
        for host, problem in sorted(failed):
            names = sorted(found[host]["recipes"])
            used = names[0] if len(names) == 1 else f"{len(names)} recipes"
            lines.append(f"  - {host} ({used}): {problem}" + (f". Roux downloads from {' and '.join(spare[host])} instead" if host in spare else ""))
    with open(summary_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    for line in lines:
        say(line)
    return 1 if len(failed) > len(spare) else 0


def index(sources):
    entries, _ = all_sources()
    old = read_index()
    lines, done = [], 0
    for entry in entries:
        done += 1
        cached = os.path.join(sources, entry["file"])
        tree = old.get(entry["sha256"])
        if not tree and os.path.exists(cached) and file_sha256(cached) == entry["sha256"]:
            tree = tree_sha256(cached)
        if tree:
            lines.append(f"{entry['sha256']} {tree} {entry['file']}")
        if done % 50 == 0 or done == len(entries):
            progress("Content hashes", done, len(entries))
    with open(TREE_INDEX, "w", encoding="utf-8") as handle:
        handle.write("# sha256 of the archive, content hash of its files (lib/build/sources.py), file name\n")
        handle.write("\n".join(sorted(lines, key=lambda l: l.split()[2])) + "\n")
    say(f"Wrote content hashes for {len(lines)} of {len(entries)} sources to {os.path.relpath(TREE_INDEX, ROOT)}")
    return 0


def tree(sha256):
    found = read_index().get(sha256)
    if found:
        print(found)
    return 0 if found else 1


def verify(path, sha256):
    expected = read_index().get(sha256)
    return 0 if expected and tree_sha256(path) == expected else 1


def main():
    usage = "Usage: sources.py status SOURCES STATE SUMMARY [--offline|--quick] | hosts STATE SUMMARY | upstream SOURCES [RECIPE]... | index SOURCES | tree SHA256 | verify FILE SHA256 | download URL FILE NAME RETRIES | archive URL FILE | mirror RECIPE URL"
    if len(sys.argv) < 3:
        sys.exit(usage)
    command, args = sys.argv[1], sys.argv[2:]
    stoppable()
    if command == "status" and len(args) in (3, 4):
        return status(args[0], args[1], args[2], "--offline" not in args[3:], STARTUP_CHECKS if "--quick" in args[3:] else 0)
    if command == "hosts" and len(args) == 2:
        return hosts(args[0], args[1])
    if command == "upstream":
        return upstream(args[0], args[1:])
    if command == "index" and len(args) == 1:
        return index(args[0])
    if command == "tree" and len(args) == 1:
        return tree(args[0])
    if command == "download" and len(args) == 4:
        sys.exit(download(args[0], args[1], args[2], int(args[3])) or 0)
    if command == "archive" and len(args) == 2:
        return 0 if git_archive(args[0], args[1]) else 1
    if command == "mirror" and len(args) == 2:
        print(next((mirror for _, url, _, _, mirror in recipe.recipe_sources(args[0]) if url == args[1]), ""))
        return 0
    if command == "verify" and len(args) == 2:
        return verify(args[0], args[1])
    sys.exit(usage)


if __name__ == "__main__":
    sys.exit(main())
