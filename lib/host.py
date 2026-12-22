import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIST = os.path.join(ROOT, "lib", "host.list")
MARKS = {"ok": "✓", "warn": "!", "fail": "✗"}
UNSAFE_PATH = re.compile(r"[\s:;'\"\\$`*?\[\]{}()<>|&#!=%]")
C_TEST = "#include <stdio.h>\nint main(void) { return puts(\"roux\") < 0; }\n"
CXX_TEST = "#include <cstdio>\n#include <string>\nint main() { return std::puts(std::string(\"roux\").c_str()) < 0; }\n"
TRACE = []
TRACE_LIMIT = 4000
CURRENT = threading.local()
SCRATCH = {}


def note(command, result=None, error=None, started=None):
    TRACE.append({"program": getattr(CURRENT, "name", ""), "command": command, "result": result, "error": error,
                  "seconds": time.monotonic() - started if started else 0})


def run(command, source=None, cwd=None):
    started = time.monotonic()
    try:
        result = subprocess.run(command, input=source, capture_output=True, text=True, timeout=120, cwd=cwd)
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        note(command, error=str(error), started=started)
        return None
    note(command, result, started=started)
    return result


def load(path=LIST):
    found, current = {"program": [], "built": []}, None
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            text = line.split("#", 1)[0].strip()
            if text.startswith("[") and text.endswith("]"):
                current = text[1:-1]
            elif text and current in found:
                found[current].append([part.strip() for part in text.split("|")])
    programs = [{"name": row[0], "need": row[1], "minimum": "" if row[2] == "-" else row[2], "purpose": row[3],
                 "problem": ""} for row in found["program"]]
    built = [{"name": row[0], "recipe": row[1], "args": row[2].split()} for row in found["built"]]
    return programs, built


def os_release(path="/etc/os-release"):
    fields = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                key, sep, value = line.strip().partition("=")
                if sep and key:
                    fields[key] = value.strip().strip("\"'")
    except OSError:
        pass
    return fields


def numbers(text):
    match = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text or "") or re.fullmatch(r"\s*(\d+)()()\s*", text or "")
    return tuple(int(part or 0) for part in match.groups()) if match else None


def version_problem(path, program):
    if not program["minimum"]:
        return ""
    args = ["-dumpfullversion", "-dumpversion"] if program["name"] in ("cc", "gcc", "g++") else ["--version"]
    result = run([path] + args)
    found = numbers((result.stdout + result.stderr) if result else "")
    if not found:
        return "its version cannot be read"
    if found < numbers(program["minimum"]):
        text = result.stdout + result.stderr
        shown = (re.search(r"\d+\.\d+(?:\.\d+)?", text) or re.search(r"\d+", text)).group(0)
        return f"version {shown} is older than {program['minimum']}"
    return ""


ELF_MACHINES = {3: "x86", 8: "MIPS", 40: "ARM", 62: "x86_64", 183: "AArch64", 243: "RISC-V"}


def elf_summary(path):
    try:
        with open(path, "rb") as handle:
            head = handle.read(20)
    except OSError:
        return ""
    if head[:4] != b"\x7fELF":
        return "(not an ELF program)"
    order = "little" if head[5] == 1 else "big"
    machine = int.from_bytes(head[18:20], order)
    return f"(ELF {32 if head[4] == 1 else 64}-bit {ELF_MACHINES.get(machine, f'machine {machine}')})"


def run_problem(program):
    started = time.monotonic()
    try:
        ran = subprocess.run([program], capture_output=True, text=True, timeout=120)
    except OSError as error:
        note([program], error=f"{error} {elf_summary(program)}".strip(), started=started)
        return error.strerror or str(error)
    except subprocess.SubprocessError as error:
        note([program], error=str(error), started=started)
        return "it did not finish"
    note([program], ran, started=started)
    if ran.returncode < 0:
        return f"stopped by signal {-ran.returncode}"
    return f"exit status {ran.returncode}" if ran.returncode else ""


def compiler_probe(language, source):
    def probe(path, work):
        program = os.path.join(tempfile.mkdtemp(dir=work), "probe")
        built = run([path, "-x", language, "-", "-o", program], source)
        if not built or built.returncode != 0:
            return "cannot build a test program"
        problem = run_problem(program)
        return f"builds programs that do not run: {problem}" if problem else ""
    return probe


def perl_probe(path, work):
    result = run([path, "-MIPC::Cmd", "-MFindBin", "-MFile::Compare", "-MFile::Copy", "-e", "1"])
    return "" if result and result.returncode == 0 else "is missing modules OpenSSL needs"


def cc32_probe(path, work):
    program = os.path.join(tempfile.mkdtemp(dir=work), "probe")
    built = run([path, "-m32", "-x", "c", "-", "-o", program], C_TEST)
    if not built or built.returncode != 0:
        return "cannot build a 32-bit test program"
    problem = run_problem(program)
    return f"builds 32-bit programs that do not run: {problem}" if problem else ""


def make_probe(path, work):
    result = run([path, "--version"])
    return "" if result and "GNU Make" in result.stdout else "is not GNU Make"


def curl_probe(path, work):
    result = run([path, "--version"])
    protocols = next((line for line in (result.stdout if result else "").splitlines() if line.startswith("Protocols:")), "")
    return "" if "https" in protocols.split() else "cannot download over HTTPS"


def tar_probe(path, work):
    for mode, suffix in (("w:gz", "tar.gz"), ("w:bz2", "tar.bz2"), ("w:xz", "tar.xz")):
        archive = os.path.join(work, "probe." + suffix)
        target = os.path.join(work, "unpack-" + suffix)
        try:
            with tarfile.open(archive, mode) as handle:
                info = tarfile.TarInfo("probe/roux")
                info.size = 4
                handle.addfile(info, io.BytesIO(b"roux"))
        except (OSError, tarfile.TarError, ImportError):
            continue
        os.makedirs(target)
        result = run([path, "--no-same-owner", "-xf", archive, "-C", target])
        try:
            with open(os.path.join(target, "probe", "roux"), "rb") as handle:
                good = handle.read() == b"roux"
        except OSError:
            good = False
        if not result or result.returncode != 0 or not good:
            return f"cannot unpack a .{suffix} archive"
    return ""


COMMANDS = {"cc32": "cc"}
SHARED_NEEDS = ("bootstrap", "optional")

PROBES = {
    "cc": compiler_probe("c", C_TEST),
    "gcc": compiler_probe("c", C_TEST),
    "g++": compiler_probe("c++", CXX_TEST),
    "cc32": cc32_probe,
    "perl": perl_probe,
    "make": make_probe,
    "curl": curl_probe,
    "tar": tar_probe,
}


def survey(quick=False):
    programs, built = load()
    scratch = os.environ.get("ROUX_OUT_ROOT")
    if not scratch or not os.path.isdir(scratch) or not runs_programs(scratch):
        scratch = None
    with tempfile.TemporaryDirectory(prefix=".roux-host-", dir=scratch) as work:
        SCRATCH["survey"] = work
        def check(program):
            CURRENT.name = program["name"]
            path = shutil.which(COMMANDS.get(program["name"], program["name"]))
            program["path"] = path or ""
            if not path:
                program["problem"] = "missing"
            elif program["need"] not in SHARED_NEEDS and program["need"] in arch_needs():
                program["problem"] = PROBES[program["name"]](path, work)
            elif not quick:
                probe = PROBES.get(program["name"])
                program["problem"] = (probe(path, work) if probe else "") or version_problem(path, program)
        if quick:
            for program in programs:
                check(program)
        else:
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
                list(pool.map(check, programs))
    return programs, built


def runs_programs(path):
    try:
        with tempfile.TemporaryDirectory(prefix=".roux-host-", dir=path) as work:
            script = os.path.join(work, "probe")
            with open(script, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/sh\nexit 0\n")
            os.chmod(script, 0o755)
            ran = run([script])
            return bool(ran) and ran.returncode == 0
    except OSError:
        return False


def places():
    names = (("the Roux checkout", "ROUX_ROOT"), ("output/", "ROUX_OUT_ROOT"), ("sources/", "ROUX_SOURCES"),
             ("the workspace", "ROUX_WORKSPACE"), ("the temporary folder", "TMPDIR"), ("the ccache", "ROUX_CCACHE_DIR"))
    return [(label, os.environ[key]) for label, key in names if os.environ.get(key)]


def folder_problems():
    problems, seen = [], set()
    for label, path in places():
        if UNSAFE_PATH.search(path):
            problems.append(f"{label} is at {path}, and build systems break on spaces and shell characters in paths")
            continue
        if not os.path.isdir(path):
            continue
        if mount_options(os.path.realpath(path)).rpartition("(")[2].startswith(("tmpfs", "ramfs")):
            problems.append(f"{label} is at {path}, which is held in memory, so move it to a disk")
            continue
        device = os.stat(path).st_dev
        if device in seen:
            continue
        seen.add(device)
        try:
            with tempfile.TemporaryDirectory(prefix=".roux-host-", dir=path) as work:
                open(os.path.join(work, "probe"), "w").close()
                try:
                    os.symlink("probe", os.path.join(work, "link"))
                except OSError:
                    problems.append(f"{label} is on a file system without symbolic links")
                open(os.path.join(work, "case"), "w").close()
                if os.path.exists(os.path.join(work, "CASE")):
                    problems.append(f"{label} is on a file system that ignores letter case")
        except OSError as error:
            problems.append(f"{label} cannot be written to ({error.strerror})")
            continue
        if not runs_programs(path):
            problems.append(f"{label} is on a file system that cannot run programs (mounted noexec?)")
    return problems


def ccache_state(programs):
    setting = os.environ.get("ROUX_CCACHE", "auto")
    present = not next(p for p in programs if p["name"] == "ccache")["problem"]
    if setting not in ("auto", "0", "1"):
        return "warn", f"ROUX_CCACHE={setting} is not auto, 0 or 1, so Roux treats it as auto" + ("" if present else "; ccache is not installed")
    if setting == "0":
        return "ok", "turned off (ROUX_CCACHE=0)"
    if present:
        return "ok", f"in use (ROUX_CCACHE={setting})"
    if setting == "1":
        return "fail", "ROUX_CCACHE=1 but ccache is not installed"
    return "warn", "not installed; rebuilds are slower"


def built_problems(built):
    host_out = os.path.join(os.environ.get("ROUX_OUT_ROOT") or os.path.join(ROOT, "workspace/output"), "host")
    def broken(tool):
        if not os.path.exists(os.path.join(host_out, "stamp", tool["recipe"])):
            return None
        result = run([os.path.join(host_out, "usr", "bin", tool["name"])] + tool["args"])
        return tool["recipe"] if not result or result.returncode != 0 else None
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        return [recipe for recipe in pool.map(broken, built) if recipe]


def install_advice(programs, path="/etc/os-release"):
    wanted = [p["name"] for p in programs
              if p["problem"] and not (p["name"] == "ccache" and os.environ.get("ROUX_CCACHE") == "0")]
    if not wanted:
        return []
    script = '. "$ROUX_ROOT/lib/host.sh"; ROUX_HOST_ADVICE "$@"'
    env = dict(os.environ, ROUX_ROOT=ROOT, ROUX_OS_RELEASE=path)
    try:
        result = subprocess.run(["sh", "-c", script, "sh"] + wanted, capture_output=True, text=True, env=env, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return [f"Install these programs: {' '.join(wanted)}"]
    return [line for line in result.stdout.splitlines() if line]


def built_tools():
    with open(os.path.join(ROOT, "packages/recipes", "host", "host-tools.roux"), encoding="utf-8") as handle:
        for line in handle:
            key, sep, value = line.partition("=")
            if sep and key.strip() == "host_depends":
                return [name[5:] if name.startswith("host-") else name for name in value.split()]
    return []


def arch_needs():
    arch = os.environ.get("ROUX_ARCH", "")
    path = os.path.join(ROOT, "config", "arch", arch + ".conf")
    if not arch or not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            key, sep, value = line.strip().partition("=")
            if sep and key == "ARCH_HOST_NEEDS":
                return value.strip("\"'").split()
    return []


def describe(programs, need):
    return [p["name"] if p["problem"] == "missing" else f"{p['name']} ({p['problem']})"
            for p in programs if p["need"] == need and p["problem"]]


def blockers(programs, folders):
    found = describe(programs, "bootstrap") + folders
    for need in arch_needs():
        found += describe(programs, need)
    if ccache_state(programs)[0] == "fail":
        found.append("ccache (ROUX_CCACHE=1)")
    return found


def host_rows(programs, built, folders):
    bad = describe(programs, "bootstrap")
    gaps = [p for p in programs if p["need"] == "optional" and p["problem"] and p["name"] != "ccache"]
    state, detail = ccache_state(programs)
    rows = [
        ("fail" if bad else "ok", "Host bootstrap programs", "missing or broken: " + ", ".join(bad) if bad else "all present and working"),
        ("warn" if gaps else "ok", "Optional host programs",
         "; ".join(f"{p['name']} for {p['purpose']}" if p["problem"] == "missing" else f"{p['name']} ({p['problem']}) for {p['purpose']}"
                   for p in gaps) if gaps else "all present"),
        (state, "ccache", detail),
        ("fail" if folders else "ok", "Build folders", "; ".join(folders) if folders else "can run programs, and symbolic links and letter case work"),
    ]
    broken = built_problems(built)
    if broken:
        rows.append(("fail", "Built host tools", f"built but no longer run: {', '.join(broken)}; ./roux rebuild {' '.join(broken)}"))
    for need in sorted({p["need"] for p in programs} - set(SHARED_NEEDS)):
        rows_for = [p for p in programs if p["need"] == need]
        wanted = need in arch_needs()
        missing = [p for p in rows_for if p["problem"]]
        state = "ok" if not missing else ("fail" if wanted else "warn")
        detail = "; ".join(f"{p['name']} ({p['problem']}) for {p['purpose']}" for p in missing) or "present and working"
        rows.append((state, f"Host {need} support", detail))
    if os.geteuid() == 0:
        rows.append(("warn", "User", "running as root is not needed, and leaves root-owned files in output/ and sources/"))
    return rows


def python_report():
    programs, _ = load()
    minimum = next(p["minimum"] for p in programs if p["name"] == "python3")
    if sys.version_info[:3] < numbers(minimum):
        print(f"Roux needs Python {minimum} or newer, and python3 is {sys.version.split()[0]}", file=sys.stderr)
        return 1
    return 0


def mount_options(path):
    best, options = "", ""
    try:
        with open("/proc/self/mountinfo", encoding="utf-8") as handle:
            for line in handle:
                fields = line.split()
                point = fields[4].replace("\\040", " ")
                if (path == point or path.startswith(point.rstrip("/") + "/")) and len(point) >= len(best):
                    kind = fields[fields.index("-") + 1] if "-" in fields else "?"
                    best, options = point, f"{kind} {fields[5]}"
    except (OSError, IndexError, ValueError):
        return "unknown"
    return f"{best} ({options})" if best else "unknown"


def diagnostics_path():
    base = os.environ.get("ROUX_OUT_ROOT") or os.path.join(ROOT, "workspace/output")
    for folder in (os.path.join(base, "diagnostics"), os.path.join(os.environ.get("ROUX_WORKSPACE") or os.path.join(ROOT, "workspace"), "tmp")):
        try:
            os.makedirs(folder, exist_ok=True)
            path = os.path.join(folder, "host-check.txt")
            with open(path, "a", encoding="utf-8"):
                pass
            return path
        except OSError:
            continue
    return ""


def write_diagnostics(programs, folders, rows):
    CURRENT.name = ""
    path = diagnostics_path()
    if not path:
        return ""
    home = os.path.expanduser("~")
    def tidy(text):
        text = str(text)
        return text.replace(home, "~") if home and home != "/" else text
    def clip(text):
        text = (text or "").strip()
        return text if len(text) <= TRACE_LIMIT else text[:TRACE_LIMIT] + f"\n[{len(text) - TRACE_LIMIT} more characters]"
    release = os_release()
    uname = os.uname()
    commit = run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"])
    lines = [
        "Roux host check diagnostics",
        f"Written: {time.strftime('%Y-%m-%d %H:%M:%S %Z')}",
        f"Roux commit: {commit.stdout.strip() if commit and commit.returncode == 0 else 'unknown'}",
        f"Distribution: {release.get('PRETTY_NAME') or release.get('NAME') or 'unknown'}",
        f"Kernel: {uname.sysname} {uname.release} {uname.machine}",
        f"Python: {sys.version.split()[0]} at {tidy(sys.executable)}",
        f"User: {'root' if os.geteuid() == 0 else 'not root'}",
        "",
        "Environment:",
    ]
    for key in sorted(os.environ):
        if key in ("PATH", "CC", "CXX", "CFLAGS", "CXXFLAGS", "CPPFLAGS", "LDFLAGS", "LIBS", "CPATH", "LIBRARY_PATH",
                   "LD_LIBRARY_PATH", "LD_PRELOAD", "PKG_CONFIG_PATH", "CCACHE_DIR", "TMPDIR", "LANG", "LC_ALL") \
                or key.startswith("ROUX_"):
            lines.append(f"  {key}={tidy(os.environ[key])}")
    lines += ["", "Folders:"]
    for label, folder in places() + [("test programs ran in", SCRATCH.get("survey", ""))]:
        if folder:
            lines.append(f"  {label}: {tidy(folder)} on {tidy(mount_options(os.path.realpath(folder)))}")
    lines += ["", "Report:"]
    lines += [f"  {MARKS[state]} {name}: {tidy(detail)}" for state, name, detail in rows]
    lines += [f"  folder problem: {tidy(problem)}" for problem in folders]
    failed = [p for p in programs if p["problem"]]
    lines += ["", "Programs with problems:" if failed else "Programs with problems: none"]
    for program in failed:
        where = program.get("path") or ""
        lines.append(f"  {program['name']} ({program['need']}): {program['problem']}")
        if where:
            lines.append(f"    found at {tidy(where)}, which is {tidy(os.path.realpath(where))}")
    compilers = [p for p in programs if p["name"] in ("cc", "gcc", "g++") and p.get("path")]
    if compilers:
        lines += ["", "Compilers:"]
        for program in compilers:
            machine = run([program["path"], "-dumpmachine"])
            version = run([program["path"], "-dumpfullversion", "-dumpversion"])
            lines.append(f"  {program['name']}: {tidy(os.path.realpath(program['path']))}, "
                         f"targets {machine.stdout.strip() if machine else '?'}, version {version.stdout.strip() if version else '?'}")
    lines += ["", "Commands run for programs with problems:"]
    names = {p["name"] for p in failed}
    for entry in TRACE:
        if entry["program"] not in names:
            continue
        lines.append(f"  [{entry['program']}] $ {tidy(' '.join(entry['command']))}  ({entry['seconds']:.2f} s)")
        if entry["error"]:
            lines.append(f"    could not run: {tidy(entry['error'])}")
            continue
        result = entry["result"]
        lines.append(f"    exit status {result.returncode}")
        for label, text in (("stdout", result.stdout), ("stderr", result.stderr)):
            if text and text.strip():
                lines.append(f"    {label}:")
                lines += ["      " + tidy(line) for line in clip(text).splitlines()]
    try:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    except OSError:
        return ""
    return path


def report(quick):
    programs, built = survey(quick)
    folders = folder_problems()
    bad = blockers(programs, folders)
    if quick:
        if bad:
            print("The host cannot build yet: " + "; ".join(bad) + ". ./roux setup says how to fix it", file=sys.stderr)
            saved = write_diagnostics(programs, folders, [])
            if saved:
                print(f"Details for a bug report are in {saved}", file=sys.stderr)
        return 1 if bad else 0
    release = os_release()
    print(f"Host: {release.get('PRETTY_NAME') or release.get('NAME') or 'unknown distribution'}")
    rows = host_rows(programs, built, folders)
    for state, name, detail in rows:
        print(f"{MARKS[state]}  {name}: {detail}")
    for line in install_advice(programs):
        print(line)
    print(f"Roux builds the rest itself into output/host: {', '.join(built_tools())}, and its own cross toolchain")
    if bad or any(state == "fail" for state, _, _ in rows):
        saved = write_diagnostics(programs, folders, rows)
        if saved:
            print(f"Details for a bug report are in {saved}")
    else:
        stale = os.path.join(os.environ.get("ROUX_OUT_ROOT") or os.path.join(ROOT, "workspace/output"), "diagnostics", "host-check.txt")
        try:
            os.remove(stale)
        except OSError:
            pass
    return 1 if bad else 0


def main():
    command = sys.argv[1] if len(sys.argv) == 2 else ""
    if command == "python":
        sys.exit(python_report())
    if command in ("check", "quick"):
        sys.exit(report(command == "quick"))
    sys.exit("Usage: host.py check|quick|python")


if __name__ == "__main__":
    main()
