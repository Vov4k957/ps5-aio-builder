"""A seekable private file for the Hub's buffered LFS path, without an upload copy."""
from contextlib import contextmanager, ExitStack
import io
import os
from pathlib import Path
import shutil

from wire import require, PACKED

GIB = 1 << 30
MAX_RAM = 6 * GIB


class SplitFile(io.BufferedIOBase):
    def __init__(self, disk, tail, boundary, length):
        super().__init__()
        require(0 < boundary <= length and (tail is not None) == (length > boundary),
                "split geometry")
        self.disk, self.tail = disk, tail
        self.boundary, self.length = boundary, length
        self.pos, self.sealed = 0, False

    def readable(self):
        return True

    def writable(self):
        return not self.sealed

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=os.SEEK_SET):
        require(not self.closed and whence in (0, 1, 2), "invalid seek")
        pos = (0, self.pos, self.length)[whence] + offset
        require(0 <= pos <= self.length, "seek bounds")
        self.pos = pos
        return pos

    def _spans(self, n):
        require(not self.closed and 0 <= n <= self.length - self.pos, "scratch range")
        first = max(0, min(n, self.boundary - self.pos))
        if first:
            self.disk.seek(self.pos)
            yield self.disk, first
            self.pos += first
        if n > first:
            self.tail.seek(self.pos - self.boundary)
            yield self.tail, n - first
            self.pos += n - first

    def read(self, size=-1):
        left = self.length - self.pos
        n = left if size is None or size < 0 else min(left, size)
        require(n <= 128 << 20, "unbounded read")
        parts = []
        for f, m in self._spans(n):
            data = f.read(m)
            require(len(data) == m, "scratch read")
            parts.append(data)
        return b"".join(parts)

    def readinto(self, b):
        data = self.read(len(b))
        memoryview(b)[:len(data)] = data
        return len(data)

    def write(self, data):
        require(not self.sealed, "already sealed")
        pos = 0
        for f, m in self._spans(len(data)):
            require(f.write(memoryview(data)[pos:pos+m]) == m, "scratch write")
            pos += m
        return pos

    def flush(self):
        self.disk.flush()
        if self.tail is not None:
            self.tail.flush()

    def seal(self):
        self.flush()
        self.sealed = True
        self.seek(0)


def capacity(free, shared, available):
    # VM-specific, after checkout and dependency installation. Never prune the runner.
    disk = min(PACKED, (free - 2 * GIB) // 4096 * 4096)
    tail = PACKED - disk
    require(disk > 0 and tail <= MAX_RAM and available >= tail + 4 * GIB
            and (tail == 0 or shared >= tail + GIB // 2), "runner capacity")
    return disk, tail


def available_ram():
    lines = Path("/proc/meminfo").read_text(encoding="ascii").splitlines()
    n = int(next(l for l in lines if l.startswith("MemAvailable:")).split()[1]) * 1024
    limit = Path("/sys/fs/cgroup/memory.max")
    if limit.is_file() and limit.read_text().strip() != "max":
        n = min(n, int(limit.read_text()) - int(limit.with_name("memory.current").read_text()))
    return n


@contextmanager
def scratch(folder):
    shm = Path("/dev/shm")
    memfree = shutil.disk_usage(shm).free if shm.is_dir() and shm.stat().st_dev != folder.stat().st_dev else 0
    size, extra = capacity(shutil.disk_usage(folder).free, memfree, available_ram())
    import tempfile
    with ExitStack() as stack:
        def reserve(directory, n):
            f = stack.enter_context(tempfile.TemporaryFile(dir=directory, mode="w+b", buffering=0))
            os.posix_fallocate(f.fileno(), 0, n)
            require(os.fstat(f.fileno()).st_size == n, "reservation")
            return f
        main = reserve(folder, size)
        end = reserve(shm, extra) if extra else None
        with SplitFile(main, end, size, PACKED) as f:
            yield f
