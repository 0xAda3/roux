"""Opens source archives, with separate programs for the formats Python may be built without."""

import contextlib
import subprocess
import tarfile

UNPACKERS = {b"BZh": "bzip2", b"LZIP": "lzip"}


@contextlib.contextmanager
def open_tar(path):
    try:
        archive = tarfile.open(path, "r:*")
    except tarfile.ReadError:
        with open(path, "rb") as handle:
            start = handle.read(4)
        tool = next((tool for mark, tool in UNPACKERS.items() if start.startswith(mark)), None)
        if not tool:
            raise
        with subprocess.Popen([tool, "-dc", path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as unpack:
            with tarfile.open(fileobj=unpack.stdout, mode="r|") as archive:
                yield archive
        return
    with archive:
        yield archive
