"""Download fixed revisions only. No authorization on public or redirected requests."""
from contextlib import contextmanager, ExitStack
from io import BufferedReader, RawIOBase
from urllib.parse import urlsplit

from archive import HOST, guard, require_tls


class Chunks(RawIOBase):
    def __init__(self, chunks):
        super().__init__()
        self.chunks, self.buf = iter(chunks), memoryview(b"")

    def readable(self):
        return True

    def readinto(self, data):
        while not self.buf:
            block = next(self.chunks, None)
            if block is None:
                return 0
            self.buf = memoryview(block)
        n = min(len(data), len(self.buf))
        data[:n] = self.buf[:n]
        self.buf = self.buf[n:]
        return n


def allowed(url):
    p = urlsplit(url)
    return (p.scheme == "https" and not p.username and not p.password and not p.fragment
            and p.port in (None, 443) and p.hostname and
            (p.hostname == "huggingface.co" or p.hostname.endswith((".hf.co", ".huggingface.co"))))


def redirect(r, size, digest, revision):
    guard(r.status_code in (302, 307) and
          r.headers.get("x-linked-size") == str(size) and
          r.headers.get("x-linked-etag", "").strip('"') == digest and
          r.headers.get("x-repo-commit") == revision, "source-header")
    address = r.headers.get("location", "")
    guard(allowed(address), "source-url")
    return address


@contextmanager
def source(repo, path, revision, size, digest, *, private=False):
    """Check linked metadata before the first byte. Consume exactly once."""
    import httpx
    address = f"{HOST}/{repo}/resolve/{revision}/{path}"
    guard(urlsplit(address).hostname == "huggingface.co" and allowed(address), "source-url")
    headers = {"Accept-Encoding": "identity"}
    if private:
        from archive import hashed, DESTINATION
        from donor import FILE, SIZE, SHA
        guard(hashed(repo.lower()) == DESTINATION and (path, size, digest) == (FILE, SIZE, SHA)
              and len(revision) == 40 and all(c in "0123456789abcdef" for c in revision), "source-url")
        from huggingface_hub.utils import build_hf_headers
        headers.update(build_hf_headers(token=True))
    with ExitStack() as stack:
        def client():
            return stack.enter_context(httpx.Client(timeout=180, trust_env=False, follow_redirects=False,
                                       event_hooks={"request": [require_tls]}))
        # Never pass the private token, forwarding headers or cookies to the data CDN.
        with client().stream("GET", address, headers=headers) as origin:
            storage = redirect(origin, size, digest, revision)
        data = stack.enter_context(client().stream("GET", storage, headers={"Accept-Encoding": "identity"}))
        guard(data.status_code == 200 and data.headers.get("content-encoding", "identity") == "identity"
              and data.headers.get("content-length", str(size)) == str(size)
              and "content-range" not in data.headers, "transport")
        stream = stack.enter_context(BufferedReader(Chunks(data.iter_raw(chunk_size=1 << 20)), 1 << 20))
        yield stream
