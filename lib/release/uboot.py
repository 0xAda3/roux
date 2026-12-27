#!/usr/bin/env python3
"""Stop a Rockchip U-Boot drawing its version over the boot logo.

    uboot.py LOADER [LOADER...]

LOADER is a U-Boot image or a base kit's loader.img. Every copy of U-Boot in
it is patched and gets new checksums. Low battery and recovery screens stay.
A copy is only changed when its checksums are right and each instruction
sequence occurs once, so this is safe to rerun.
"""

import hashlib
import struct
import sys

MAGIC = b"LOADER  "
HEADER = struct.Struct("<8s6I")
DATA_OFFSET = 2048
SECTOR = 512
NOP = 0xd503201f
CRC_POLYNOMIAL = 0x04c10db7

# instruction context before the site, stock word
PATCHES = (
    ((0x91004821, 0xd2800000), 0x94017865),
    ((0x52800022, 0xd2800000), 0x9401785a),
)


def CRC_TABLE():
    table = []
    for value in range(256):
        value <<= 24
        for _ in range(8):
            value = (value << 1) ^ CRC_POLYNOMIAL if value & 0x80000000 else value << 1
        table.append(value & 0xffffffff)
    return table


def CRC(data, table=CRC_TABLE()):
    value = 0
    for byte in data:
        value = ((value << 8) & 0xffffffff) ^ table[(value >> 24) ^ byte]
    return value


def DIGEST(data, version, address, size, hash_length):
    digest = hashlib.sha256(data)
    if version:
        digest.update(struct.pack("<I", version))
    digest.update(struct.pack("<III", address, size, hash_length))
    return digest.digest()


def PATCH_COPY(image, start):
    magic, version, reserved, address, size, crc, hash_length = HEADER.unpack_from(image, start)
    data = bytearray(image[start + DATA_OFFSET:start + DATA_OFFSET + size])
    hash_offset = start + HEADER.size
    if hash_length != hashlib.sha256().digest_size or len(data) != size:
        raise ValueError("U-Boot at %#x has an unknown header" % start)
    if crc != CRC(data) or image[hash_offset:hash_offset + hash_length] != DIGEST(data, version, address, size, hash_length):
        raise ValueError("U-Boot at %#x has wrong checksums" % start)

    words = struct.unpack_from("<%dI" % (size // 4), data)
    changed = 0
    for context, stock in PATCHES:
        length = len(context)
        sites = [i for i in range(length, len(words)) if words[i] in (stock, NOP) and words[i - length:i] == context]
        if len(sites) != 1:
            raise ValueError("U-Boot site %#x has %d matches" % (stock, len(sites)))
        if words[sites[0]] != NOP:
            struct.pack_into("<I", data, sites[0] * 4, NOP)
            changed += 1

    if changed:
        image[start + DATA_OFFSET:start + DATA_OFFSET + size] = data
        HEADER.pack_into(image, start, magic, version, reserved, address, size, CRC(data), hash_length)
        image[hash_offset:hash_offset + hash_length] = DIGEST(data, version, address, size, hash_length)
    return changed


def PATCH(path):
    with open(path, "rb") as loader_file:
        image = bytearray(loader_file.read())
    copies = [start for start in range(0, len(image) - DATA_OFFSET, SECTOR) if image[start:start + len(MAGIC)] == MAGIC]
    if not copies:
        raise ValueError("no U-Boot image found")
    changed = sum(1 for start in copies if PATCH_COPY(image, start))
    if changed:
        with open(path, "r+b") as loader_file:
            loader_file.write(image)
    return changed


def MAIN():
    if len(sys.argv) < 2:
        print("usage: %s LOADER [LOADER...]" % sys.argv[0], file=sys.stderr)
        return 2

    status = 0
    for path in sys.argv[1:]:
        try:
            changed = PATCH(path)
            print("%s: %s" % (path, "patched %d copies" % changed if changed else "already patched"))
        except ValueError as error:
            print("%s: %s" % (path, error), file=sys.stderr)
            status = 1
    return status


if __name__ == "__main__":
    raise SystemExit(MAIN())
