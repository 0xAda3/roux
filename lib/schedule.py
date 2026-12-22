import os
import shlex
import subprocess
import sys
import time

from memory import available_mib, job_limit, memory_problem, reserve_mib, wait_until_clear

PAUSED = os.path.join(os.environ.get("ROUX_ROOT", ""), ".state/paused")


def recipe_fields(cache, name):
    path = os.path.join(cache, name + ".sh")
    if not os.path.exists(path):
        sys.exit(f"No recipe named {name}")
    fields = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            if "=" not in line or line.startswith((" ", "\t")):
                continue
            key, value = line.rstrip("\n").split("=", 1)
            if key in ("DEPENDS", "HOST_DEPENDS"):
                fields[key] = shlex.split(value)[0].split() if value else []
    return fields.get("DEPENDS", []) + fields.get("HOST_DEPENDS", [])


def closure(cache, targets):
    graph = {}
    pending = list(targets)
    while pending:
        name = pending.pop()
        if name in graph:
            continue
        graph[name] = recipe_fields(cache, name)
        pending.extend(graph[name])
    return graph


def usual_times():
    found = {}
    try:
        with open(os.path.join(os.environ.get("ROUX_OUT_ROOT", ""), "history.tsv"), encoding="utf-8") as handle:
            for line in handle:
                field = line.rstrip("\n").split("\t")
                if len(field) > 7 and field[1] == "built" and field[7].isdigit():
                    found[field[2]] = int(field[7])
    except OSError:
        pass
    return found


def progress(graph, done, running, slots, total, usual, pace):
    left = {name: usual.get(name, 60) for name in graph if name not in done}
    for name, (_, _, began) in running.items():
        left[name] = max(5, left[name] - (time.monotonic() - began) / pace)
    chains = {}

    def chain(name):
        if name not in chains:
            chains[name] = 0
            chains[name] = left[name] + max((chain(need) for need in graph[name] if need in left), default=0)
        return chains[name]

    seconds = max(sum(left.values()) / slots, max((chain(name) for name in left), default=0)) * pace
    minutes = max(1, round(seconds / 60))
    when = f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"
    print(f">>> Progress: {total - len(left)} of {total} packages, about {when} left", flush=True)


def main():
    cache, slots, command = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    separator = command.index("--")
    targets, command = command[separator + 1:], command[:separator]
    graph = closure(cache, targets)

    session = os.environ.get("ROUX_SESSION", "")
    jobs = int(os.environ["ROUX_JOBS"])
    done = {name for name in graph if session and os.path.exists(os.path.join(session, name))}
    running, failed = {}, []
    durations, longest, predecessor = {}, {}, {}
    total, usual, spent, expected = len(graph) - len(done), usual_times(), 0, 0
    while len(done) < len(graph):
        if not failed:
            ready = sorted(name for name, needs in graph.items()
                           if name not in done and name not in running and all(need in done for need in needs))
            free = jobs - sum(count for _, count, _ in running.values())
            if ready and free and len(running) < slots:
                if not running:
                    wait_until_clear(memory_problem)
                available = available_mib()
                if running and (available < reserve_mib() or os.path.exists(PAUSED)):
                    free = 0
                else:
                    free = job_limit(available, free)
            batch = ready[:min(slots - len(running), free)]
            for index, name in enumerate(batch):
                count = free // (len(batch) - index)
                env = dict(os.environ, ROUX_WORKER_JOBS=str(count))
                running[name] = subprocess.Popen(command + [name], env=env), count, time.monotonic()
                free -= count
        if not running:
            break
        if total > 1:
            progress(graph, done, running, slots, total, usual, min(3, max(0.3, (spent + 60) / (expected + 60))))
        # Readiness cannot change until a worker exits or a pause ends.
        held = os.path.exists(PAUSED)
        while all(process.poll() is None for process, _, _ in running.values()):
            time.sleep(0.05)
            if held and not os.path.exists(PAUSED):
                break
        for name, (process, _, started) in list(running.items()):
            code = process.poll()
            if code is None:
                continue
            del running[name]
            if code == 0:
                done.add(name)
                durations[name] = time.monotonic() - started
                if name in usual:
                    spent += durations[name]
                    expected += usual[name]
                parent = max((dep for dep in graph[name] if dep in longest), key=longest.get, default=None)
                predecessor[name] = parent
                longest[name] = durations[name] + longest.get(parent, 0)
            else:
                failed.append(name)

    if longest:
        end = max(longest, key=longest.get)
        chain, step = [], end
        while step is not None:
            chain.append(f"{step} ({durations[step]:.1f}s)")
            step = predecessor[step]
        print(f"Longest completed dependency chain ({longest[end]:.1f}s): " + " -> ".join(reversed(chain)), flush=True)

    if failed:
        sys.exit(f"Failed: {' '.join(failed)}")
    missing = set(graph) - done
    if missing:
        sys.exit(f"Not built because of a dependency loop: {' '.join(sorted(missing))}")


if __name__ == "__main__":
    main()
