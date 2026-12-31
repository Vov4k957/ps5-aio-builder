"""Deterministic tests. No network, private identity, external files or actual model required."""
from contextlib import nullcontext
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import archive
import audit
import donor
import publish
import gate
import packer
import scratch
import source
import wire


def deny_connections(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.bind", "socket.sendto"):
        raise AssertionError("offline only")


class TestPacking(unittest.TestCase):
    def test_lock_selection(self):
        lock = packer.identity()
        self.assertEqual(len(lock["unchanged"]), 821)
        self.assertEqual(lock["routes_sha256"], audit.ROUTE_DIGEST)
        self.assertEqual(list(audit.choice().items()), [(r["name"], r["ggml"]) for r in lock["fragments"]])
        self.assertEqual(lock["size"], audit.SIZE)
        self.assertEqual(lock["preserved_bytes"], 11965009408)
        self.assertEqual(lock["ple_bytes"], 11520258240)
        self.assertNotEqual(lock["logical_sha256"], lock["packed_sha256"])
        bad = NS(read_bytes=lambda: b"{}")
        with self.assertRaises(ValueError):
            packer.identity(bad)

    def test_scatter(self):
        # Disordered arrivals. Layer concatenation must be G0 U0 D0 G1 U1 D1 ...
        out = io.BytesIO()
        labels = [bytes([j]) * 32 for j in range(1, 7)]
        for slot in (2, 0, 1):
            b = labels[slot] + labels[slot + 3]
            h = wire.sha(b)
            r = packer.Input(io.BytesIO(b), len(b), h)
            self.assertEqual(packer.transfer(r, out, (slot * 32, 32, 2, 96), h), 64)
            r.finish()
        self.assertEqual(out.getvalue(), b"".join(labels))
        with self.assertRaises(ValueError):
            packer.put(out, 1, bytes(32))
        with self.assertRaises(ValueError):
            packer.put(out, wire.PACKED, bytes(32))
        with self.assertRaises(ValueError):
            packer.transfer(packer.Input(io.BytesIO(bytes(32)), 32, ""), None, (0, 32, 1, 0), "0"*64)

    def test_truncate_extra_damage(self):
        b = b"Z" * 32
        for data in (b[:-1], b+b, b"a" + b[1:]):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                r = packer.Input(io.BytesIO(data), len(b), wire.sha(b))
                r.take(32)
                r.finish()

    def test_spill(self):
        self.assertEqual(scratch.capacity(14_000_000_000, 7_000_000_000, 12_000_000_000)[0] % 4096, 0)
        self.assertEqual(scratch.capacity(22_000_000_000, 0, 6 << 30)[1], 0)
        for args in ((12 << 30, 0, 16 << 30), (10 << 30, 8 << 30, 16 << 30),
                     (14 << 30, 7 << 30, 4 << 30)):
            with self.assertRaises(ValueError):
                scratch.capacity(*args)
        with scratch.SplitFile(io.BytesIO(), io.BytesIO(), 131, 500) as f:
            data = bytes(range(250)) * 2
            f.write(data)
            f.seal()
            self.assertEqual(f.read(500), data)
            self.assertEqual(f.seek(-375, 2), 125)
            self.assertEqual(f.read(30), data[125:155])
            with self.assertRaises(ValueError):
                f.write(b"x")
            with self.assertRaises(ValueError):
                f.seek(501)

    def test_transport(self):
        good = {"x-linked-size": "100", "x-linked-etag": '"abc"', "x-repo-commit": "rev",
                "location": "https://cdn.hf.co/data"}
        self.assertEqual(source.redirect(NS(status_code=302, headers=good), 100, "abc", "rev"),
                         good["location"])
        for k in good:
            with self.assertRaises(archive.Block):
                source.redirect(NS(status_code=302, headers={**good, k: "other"}), 100, "abc", "rev")
        for value in ("http://cdn.hf.co/data", "https://hf.co.invalid/x", "https://x@cdn.hf.co/a",
                      "https://cdn.hf.co:991/a", "https://other.invalid/private"):
            self.assertFalse(source.allowed(value))
        with self.assertRaises(archive.Block):
            archive.require_tls(NS(url="https://cdn.hf.co/blob", headers={"authorization": "test"}))
        with io.BufferedReader(source.Chunks([b"abc", b"", b"d", b"e"])) as chunked:
            self.assertEqual(chunked.read(4), b"abcd")
            self.assertEqual(chunked.read(4), b"e")
            self.assertFalse(chunked.read(1))

    def test_scope_and_expiry(self):
        env = dict(GITHUB_REPOSITORY=gate.REPO, GITHUB_REPOSITORY_ID="1439485465",
                   GITHUB_REF="refs/heads/" + gate.BRANCH, GITHUB_RUN_ATTEMPT="1",
                   GITHUB_EVENT_NAME="push", GITHUB_ACTOR_ID="19770697", GITHUB_ACTIONS="true",
                   RUNNER_ENVIRONMENT="github-hosted", RUNNER_OS="Linux", RUNNER_ARCH="X64",
                   GITHUB_SHA="a"*40)
        gate.runner(env)
        for k in (*env, "RUNNER_DEBUG"):
            with self.assertRaises(ValueError):
                gate.runner({**env, k: "1" if k == "RUNNER_DEBUG" else "invalid"})
        now = 1400000000
        subject = gate.subject(now, gate.MIN_FREE, True, True)
        for args in ((gate.MIN_FREE-1, True, True), (gate.MIN_FREE, False, True), (gate.MIN_FREE, True, False)):
            with self.assertRaises(ValueError):
                gate.subject(now, *args)
        self.assertEqual(gate.check_subject(subject, now)[0], now)
        for msg, when in ((subject, now+7201), (subject, now-1), (subject + "\nextra", now),
                          ("automatic", now)):
            with self.assertRaises(ValueError):
                gate.check_subject(msg, when)


class TestDonor(unittest.TestCase):
    def setUp(self):
        # Same 90 names, on-disk rank ordering and expert cardinality, tiny synthetic slices.
        rows = packer.identity()["fragments"]
        coords = donor.mapping()
        self.assertEqual(len(coords), 90)
        self.specs, self.plan = [], {}
        payloads = {}
        full = bytearray()
        position = 32
        self.splits = 0
        for row in rows:
            name = row["name"]
            n = coords[name][3]
            data = b"".join(sha256(f"{name}/{i}".encode()).digest() for i in range(n))
            payloads[name] = data
            self.specs.append(dict(name=name, offset=len(full), size=len(data), sha256=wire.sha(data)))
            self.plan[name] = (0, position, 32, n, 96 if n > 1 else 0)
            full.extend(data)
            self.splits += n
            position += n*96
        self.extent = position
        raw = bytearray(b"_"*32)
        order = sorted(coords, key=lambda name: coords[name][0])
        self.assertEqual(sum(a != b["name"] for a, b in zip(order, rows)), 60)
        for k in order:
            self.plan[k] = (len(raw), *self.plan[k][1:])
            raw.extend(payloads[k])
            raw.extend(b"X"*32)
        self.raw, self.full = bytes(raw), bytes(full)
        self.assertEqual(self.splits, 7740)

    def convert(self, raw=None):
        stream = io.BytesIO(self.raw if raw is None else raw)
        source_reader = packer.Input(stream, len(self.raw), wire.sha(self.raw))
        out = io.BytesIO(b"!"*self.extent)
        donor.scatter(source_reader, out, self.specs, self.plan)
        return out

    def fold(self, out, specs=None):
        return donor.full01(out, specs or self.specs, self.plan, len(self.full), wire.sha(self.full))

    def test_scatter_full01_in_writer_order(self):
        out = self.convert()
        self.assertEqual(self.fold(out), wire.sha(self.full))
        self.assertEqual(out.getvalue()[:32], b"!"*32)
        # Gaps standing in for gate/up data have not been touched.
        for _, pos, _, n, _ in self.plan.values():
            if n > 1:
                self.assertEqual(out.getvalue()[pos+32:pos+96], b"!"*64)

    def test_bad_projection_ignored_tail_and_length(self):
        first = min(self.plan, key=lambda k: self.plan[k][0])
        raw = bytearray(self.raw)
        raw[self.plan[first][0]] ^= 1
        with self.assertRaises(donor.Mismatch) as ctx:
            self.convert(raw)
        self.assertEqual(ctx.exception.name, first)
        for bad in (self.raw[:-1], self.raw+b"X", self.raw[:-1]+b"Z", b"Z"+self.raw[1:]):
            with self.assertRaises(ValueError):
                self.convert(bad)

    def test_bad_scratch_order_and_aggregate(self):
        out = self.convert()
        with self.assertRaises(ValueError):
            self.fold(out, self.specs[::-1])
        with self.assertRaises(ValueError):
            donor.full01(out, self.specs, self.plan, len(self.full), "0"*64)
        out.seek(self.plan[self.specs[0]["name"]][1])
        out.write(b"!"*32)
        with self.assertRaises(donor.Mismatch):
            self.fold(out)
        with self.assertRaises(ValueError):
            donor.mapping(NS(read_bytes=lambda: b"{}"))

    def test_network_stop_order(self):
        # Exercise the orchestration without an HTTP connection or real token.
        lock = packer.identity()
        snap = archive.Snapshot("1"*40, False)
        when = 1400000000
        proof = gate.ticket(when)
        def run():
            publish.build(Mock(), Mock(), "offline/probe", snap, lock, Mock(), when, proof, Mock())
        with patch.object(archive.time, "time", return_value=when), patch.object(archive, "permission"), \
             patch.object(archive, "quota"), patch.object(archive, "inspect", return_value=snap), \
             patch.object(archive, "upstream") as public, patch.object(archive, "commit") as put, \
             patch.object(source, "source", side_effect=lambda *a, **k: nullcontext(io.BytesIO())) as get, \
             patch.object(donor, "read_private") as old, patch.object(donor, "complete") as xl:
            old.side_effect = donor.Mismatch("blk.10.ssm_out.weight")
            with self.assertRaises(donor.Mismatch):
                run()
            self.assertEqual(get.call_count, 1)
            self.assertTrue(get.call_args.kwargs["private"])
            public.assert_not_called()
            xl.assert_not_called()
            put.assert_not_called()
            old.side_effect = ValueError("tail")
            with self.assertRaises(archive.Block):
                run()
            self.assertEqual(get.call_count, 2)
            public.assert_not_called()
            put.assert_not_called()
            old.side_effect = None
            xl.side_effect = ValueError("base file")
            with self.assertRaises(archive.Block):
                run()
            put.assert_not_called()
            xl.side_effect = None
            xl.return_value = dict(bytes=wire.PACKED, packed_sha256="0"*64)
            with self.assertRaises(archive.Block):
                run()
            put.assert_not_called()


class TestArchive(unittest.TestCase):
    def setUp(self):
        self.lock = packer.identity()
        self.snap = archive.Snapshot("1"*40, False)
        self.when = 1400000000
        self.proof = gate.ticket(self.when)
        self.fake = "offline/probe"

    def test_strict_archive(self):
        for who in ("fake-owner", "../other", "name/extra"):
            with self.assertRaises(archive.Block):
                archive.repo_name(NS(whoami=lambda: {"name": who}))
        with self.assertRaises(archive.Block):
            archive.inspect(None, self.fake, self.lock)
        def inspect(rows, private=True):
            info = NS(sha=self.snap.head, id=self.fake, private=private, siblings=rows)
            with patch.object(archive, "DESTINATION", archive.hashed(self.fake)):
                return archive.inspect(NS(model_info=lambda *a, **k: info), self.fake, self.lock)
        ok = NS(rfilename=donor.FILE, size=donor.SIZE, lfs=NS(sha256=donor.SHA))
        self.assertEqual(inspect([ok]), self.snap)
        with self.assertRaises(archive.Block):
            inspect([ok], False)
        for rows in ([], [ok, ok], [ok, NS(rfilename=archive.TARGET, size=1, lfs=None)],
                     [ok, NS(rfilename=archive.TARGET.upper())], [ok, NS(rfilename="packed-v1")],
                     [NS(rfilename=donor.FILE, size=donor.SIZE, lfs=NS(sha256="0"*64))]):
            with self.assertRaises(archive.Block):
                inspect(rows)
        same = NS(rfilename=archive.TARGET, size=wire.PACKED, lfs=NS(sha256=self.lock["packed_sha256"]))
        existing = inspect([ok, same])
        with self.assertRaises(archive.Block):
            archive.authorize(existing, self.when, self.proof, now=self.when)

    def test_quota_and_expiry(self):
        def probe(usage, rev=self.snap.head):
            meta = NS(id=self.fake, private=True, sha=rev, used_storage=usage)
            with patch.object(archive, "DESTINATION", archive.hashed(self.fake)):
                archive.quota(NS(model_info=lambda *a, **k: meta), self.fake, self.snap)
        probe(81_000_000_000)
        probe(82_000_000_000)
        for used in (-1, 82_000_000_001, "unknown", None, True):
            with self.assertRaises(archive.Block):
                probe(used)
        with self.assertRaises(archive.Block):
            probe(81_000_000_000, "2"*40)
        for now in (self.when-1, self.when+7201):
            with self.assertRaises(archive.Block):
                archive.authorize(self.snap, self.when, self.proof, now=now)

    def test_conflict_timeout_and_readback(self):
        payload = b"fixture"
        lock = {"packed_sha256": wire.sha(payload)}
        api = Mock()
        op = NS(upload_info=NS(size=len(payload), sha256=bytes.fromhex(lock["packed_sha256"])),
                _upload_mode="lfs", _is_uploaded=True, _should_ignore=False, _remote_oid=None)
        with patch.object(wire, "PACKED", len(payload)), patch.object(archive, "permission"), \
             patch.object(archive.time, "time", return_value=self.when), patch.object(archive, "quota"), \
             patch.object(archive, "inspect") as inspect:
            def attempt(seal=True):
                with scratch.SplitFile(io.BytesIO(payload), None, len(payload), len(payload)) as out:
                    if seal:
                        out.seal()
                    return archive.commit(api, self.fake, self.snap, lock, out, self.when, self.proof,
                                          lambda **kwargs: op)
            with self.assertRaises(archive.Block):
                attempt(False)
            inspect.return_value = archive.Snapshot("2"*40, False)
            with self.assertRaises(archive.Block):
                attempt()
            api.preupload_lfs_files.assert_not_called()
            inspect.side_effect = [self.snap, archive.Snapshot("2"*40, False)]
            with self.assertRaises(archive.Block):
                attempt()
            api.preupload_lfs_files.assert_called_once()
            api.create_commit.assert_not_called()
            inspect.side_effect = None
            inspect.return_value = self.snap
            for attr, bad in (("_upload_mode", "regular"), ("_remote_oid", "foreign"), ("_should_ignore", True)):
                with patch.object(op, attr, bad), self.assertRaises(archive.Block):
                    attempt()
            api.create_commit.assert_not_called()
            api.create_commit.side_effect = TimeoutError
            with self.assertRaises(TimeoutError):
                attempt()
            api.create_commit.assert_called_once()
            kwargs = api.create_commit.call_args.kwargs
            self.assertEqual(kwargs["parent_commit"], self.snap.head)
            self.assertEqual(kwargs["operations"], [op])
            self.assertFalse(kwargs["create_pr"])
            api.create_commit.side_effect = None
            api.create_commit.return_value = NS(oid="3"*40)
            with self.assertRaises(archive.Block):
                attempt()
            after = archive.Snapshot("3"*40, True)
            inspect.side_effect = [self.snap, self.snap, after, after]
            self.assertEqual(attempt(), after)


class TestSDK(unittest.TestCase):
    def test_redirect_isolation(self):
        import httpx
        original_client = httpx.Client
        seen = []
        rev = "1" * 40
        fake = "offline/probe"
        def handler(req):
            seen.append((req.method, req.url.host, req.headers.get("authorization")))
            if req.url.host == "huggingface.co":
                return httpx.Response(302, headers={"x-linked-size": "4", "x-linked-etag": '"abc"',
                                      "x-repo-commit": rev, "location": "https://cdn.hf.co/fixture"})
            self.assertNotIn("cookie", req.headers)
            return httpx.Response(200, stream=httpx.ByteStream(b"data"))
        def fixture(**kwargs):
            return original_client(transport=httpx.MockTransport(handler), **kwargs)
        with patch.object(httpx, "Client", fixture), patch.object(donor, "SIZE", 4), \
             patch.object(donor, "SHA", "abc"), patch.object(archive, "DESTINATION", archive.hashed(fake)), \
             patch("huggingface_hub.utils.build_hf_headers", return_value={"Authorization":"offline-sentinel"}):
            with source.source(fake, donor.FILE, rev, 4, "abc", private=True) as f:
                self.assertEqual(f.read(4), b"data")
                self.assertEqual(f.read(1), b"")
            self.assertEqual(seen, [("GET", "huggingface.co", "offline-sentinel"),
                                    ("GET", "cdn.hf.co", None)])
            with source.source(fake, "x.bin", rev, 4, "abc") as f:
                self.assertEqual(f.read(4), b"data")
            self.assertTrue(all(not key for _, _, key in seen[2:]))
            with self.assertRaises(archive.Block), source.source(fake, "x.bin", rev, 4, "abc", private=True):
                self.fail("unexpected private request")

    def test_api_metadata_and_quota_contract(self):
        import httpx
        import huggingface_hub as hub
        fake = "offline/probe"
        rev = "1" * 40
        seen = []
        def handler(req):
            self.assertEqual(req.method, "GET")
            self.assertEqual(req.url.host, "huggingface.co")
            self.assertNotIn("authorization", req.headers)
            seen.append(req.url.path)
            self.assertTrue(req.url.path.startswith("/api/models/" + fake))
            if req.url.path.endswith("/auth-check/write"):
                return httpx.Response(200, json={})
            meta = {"id": fake, "sha": rev, "private": True}
            if "expand" in req.url.params:
                self.assertEqual(set(req.url.params.get_list("expand")), {"sha", "private", "usedStorage"})
                meta["usedStorage"] = 81_000_000_000
            else:
                self.assertTrue(req.url.path.endswith("/revision/main"))
                self.assertIn("blobs", req.url.params)
                meta["siblings"] = [{"rfilename": donor.FILE, "size": donor.SIZE, "lfs": {
                    "sha256": donor.SHA, "size": donor.SIZE, "pointerSize": 134}}]
            return httpx.Response(200, json=meta)
        hub.set_client_factory(lambda: httpx.Client(transport=httpx.MockTransport(handler),
                               trust_env=False, event_hooks={"request": [archive.require_tls]}))
        api = hub.HfApi(endpoint=archive.HOST, token=False)
        with patch.object(archive, "DESTINATION", archive.hashed(fake)):
            archive.permission(api, fake)
            snap = archive.inspect(api, fake, packer.identity())
            self.assertEqual(snap, archive.Snapshot(rev, False))
            archive.quota(api, fake, snap)
        self.assertEqual(len(seen), 3)

    def test_real_sdk_buffered_multipart(self):
        # Every HTTP request is intercepted in-process. No actual HF identity is used.
        import httpx
        import huggingface_hub as hub
        self.assertEqual(hub.__version__, "1.12.1")
        payload = bytes(range(251)) * 1122
        n = len(payload)
        chunk = 100000
        digest = wire.sha(payload)
        requests = []
        parts = []
        files = []
        path = "fixture/test.bin"
        parent = "c"*40
        child = "d"*40
        def handler(req):
            route = req.url.path
            requests.append((req.method, route))
            if route.endswith("/preupload/main"):
                return httpx.Response(200, json={"files": [{"path": path, "uploadMode": "lfs",
                                                          "shouldIgnore": False, "oid": None}]})
            if route.endswith("/objects/batch"):
                packet = json.loads(req.read())
                self.assertNotIn("xet", packet["transfers"])
                self.assertEqual(packet["objects"], [{"oid": digest, "size": n}])
                upload = {"href": "https://example.invalid/complete",
                          "header": {"chunk_size": str(chunk), **{
                              str(i+1): "https://example.invalid/part/" + str(i+1) for i in range(3)}}}
                return httpx.Response(200, json={"transfer": "multipart", "objects": [
                    {"oid": digest, "size": n, "actions": {"upload": upload}}]})
            if route.startswith("/part/") and req.method == "PUT":
                self.assertNotIn("authorization", req.headers)
                parts.append(req.read())
                return httpx.Response(200, headers={"etag": "offline"})
            if route == "/complete":
                self.assertEqual(len(json.loads(req.read())["parts"]), 3)
                return httpx.Response(200, json={})
            if route.endswith("/commit/main"):
                files.extend(json.loads(line) for line in req.read().splitlines())
                return httpx.Response(200, json={"commitUrl": "https://huggingface.co/offline/probe/commit/" + child,
                                                 "commitOid": child})
            raise AssertionError("unexpected offline operation")
        hub.set_client_factory(lambda: httpx.Client(transport=httpx.MockTransport(handler),
                               trust_env=False, event_hooks={"request": [archive.require_tls]}))
        api = hub.HfApi(endpoint=archive.HOST, token=False)
        with scratch.SplitFile(io.BytesIO(), io.BytesIO(), 131071, n) as out:
            out.write(payload)
            out.seal()
            op = hub.CommitOperationAdd(path_in_repo=path, path_or_fileobj=out)
            self.assertEqual(op.upload_info.sha256.hex(), digest)
            self.assertEqual(out.tell(), 0)
            api.preupload_lfs_files(repo_id="offline/probe", repo_type="model", additions=[op],
                                    revision="main", num_threads=1, create_pr=False, free_memory=False)
            self.assertEqual((op._upload_mode, op._is_uploaded, op._should_ignore, op._remote_oid),
                             ("lfs", True, False, None))
            self.assertEqual(sum(r.endswith("/commit/main") for _, r in requests), 0)
            api.create_commit(repo_id="offline/probe", repo_type="model", operations=[op],
                              revision="main", parent_commit=parent, create_pr=False, commit_message="offline")
        self.assertEqual(b"".join(parts), payload)
        self.assertEqual([len(p) for p in parts], [chunk, chunk, n - 2*chunk])
        self.assertEqual(len(files), 2)
        self.assertEqual(files[0]["value"]["parentCommit"], parent)
        self.assertEqual(files[1]["value"]["path"], path)
        self.assertEqual(files[1]["value"]["oid"], digest)
        self.assertEqual(sum(r.endswith("/objects/batch") for _, r in requests), 1)
        self.assertEqual(sum(r.endswith("/commit/main") for _, r in requests), 1)


if __name__ == "__main__":
    sys.addaudithook(deny_connections)
    os.environ.update(HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_XET="1", HF_HUB_DISABLE_PROGRESS_BARS="1",
                      HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_HUB_VERBOSITY="error")
    gate.verify()
    unittest.main(verbosity=2)
