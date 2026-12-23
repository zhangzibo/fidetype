"""Read only the fixation table in the pinned, XDR-encoded study archive.

Never deserialize R functions. Skip the large retrieval ERP vectors in chunks.
Reject unexpected data types. This is deliberately specific to this one file.
"""
import gzip
import hashlib
import struct

import numpy as np

SOURCE = "5e8776293bf1429f7dc5ee23941b3e8a76c6ac3926d19bb4ae322100c68549a7"


def check(ok):
    if not ok:
        raise ValueError("source mismatch")


class Reader:
    def __init__(self, stream):
        self.stream = stream
        self.symbols = []

    def integer(self):
        return struct.unpack(">i", self.stream.read(4))[0]

    def skip(self, size):
        while size:
            block = self.stream.read(min(size, 65536))
            check(block)
            size -= len(block)

    def item(self, keep=False):
        flags = self.integer()
        kind = flags & 255
        if kind == 255:
            return self.symbols[(flags >> 8 or self.integer()) - 1]
        if kind in (0, 251, 252, 253, 254):
            return None
        if kind == 1:
            name = self.item(True)
            self.symbols.append(name)
            return name
        if kind == 9:
            size = self.integer()
            if size == -1:
                return None
            check(0 <= size < 65536)
            return self.stream.read(size).decode()
        if kind == 2:
            return self.pair(flags, keep)
        if kind == 22:
            self.symbols.append(None)
            self.item()
            self.item()
            return None
        if kind == 238:
            for _ in range(3):
                self.item()
            check(not keep)
            return None
        check(kind in (10, 13, 14, 16, 19))
        n = self.integer()
        check(0 <= n <= (20000 if keep else 63000000))
        value = None
        if kind in (16, 19):
            check(n < 20000)
            value = [self.item(keep) for _ in range(n)]
        elif keep:
            typ = ">f8" if kind == 14 else ">i4"
            value = np.frombuffer(self.stream.read(n * np.dtype(typ).itemsize), dtype=typ, count=n)
        else:
            self.skip(n * (8 if kind == 14 else 4))
        attrs = self.item(keep) if flags & 512 else None
        if keep and attrs and "levels" in attrs:
            levels = attrs["levels"]
            value = [levels[k - 1] if 1 <= k <= len(levels) else None for k in value]
        if keep and attrs and "names" in attrs:
            value = dict(zip(attrs["names"], value, strict=True))
        return value

    def pair(self, flags, keep):
        if flags & 512:
            self.item()
        key = self.item(True) if flags & 1024 else None
        value = self.item(keep or key == "fix")
        if key == "fix":
            return {"fix": value}
        more = self.item(keep)
        return {key: value, **(more or {})}


def fixation_table(path):
    with path.open("rb") as source:
        check(hashlib.file_digest(source, "sha256").hexdigest() == SOURCE)
        source.seek(0)
        with gzip.GzipFile(fileobj=source) as stream:
            header = stream.read(28)
            check(header.startswith(b"RDX3\nX\n") and header.endswith(b"UTF-8"))
            columns = Reader(stream).item()["fix"]
    check(len(columns) == 11 and all(len(x) == 18373 for x in columns.values()))
    return columns
