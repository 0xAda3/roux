#!/usr/bin/env python3
"""Wraps a kernel or ramdisk in the header U-Boot's bootm expects."""
import argparse
import struct
import sys
import zlib

MAGIC = 0x27051956
LINUX, ARM, UNCOMPRESSED = 5, 2, 0
KINDS = {"kernel": 2, "ramdisk": 3}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=sorted(KINDS))
    parser.add_argument("source")
    parser.add_argument("target")
    parser.add_argument("--name", default="")
    parser.add_argument("--load", type=lambda text: int(text, 0), default=0)
    args = parser.parse_args()
    with open(args.source, "rb") as handle:
        data = handle.read()
    if not data:
        sys.exit(f"{args.source} is empty")

    def header(checksum):
        return struct.pack(">7I4B32s", MAGIC, checksum, 0, len(data), args.load, args.load, zlib.crc32(data),
                           LINUX, ARM, KINDS[args.kind], UNCOMPRESSED, args.name.encode()[:32])

    with open(args.target, "wb") as handle:
        handle.write(header(zlib.crc32(header(0))))
        handle.write(data)


main()
