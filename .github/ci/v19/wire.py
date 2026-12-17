"""Loopback-only test of overlapping STORs using the real title FTP client."""
from pathlib import Path
import socket, socketserver, subprocess, sys, threading, shutil, time

ci, app, llama = map(Path, sys.argv[1:])
stored = {}
errors = []
site = []

class FTP(socketserver.StreamRequestHandler):
    def handle(self):
        def reply(s):
            self.wfile.write((s+"\r\n").encode())
        reply("220 Test")
        listener = None
        try:
            for cmd in self.rfile:
                op, _, arg = cmd.decode().strip().partition(" ")
                if op in ("USER", "PASS", "TYPE", "REST"):
                    reply(dict(USER="331 Password", PASS="230 OK", TYPE="200 OK", REST="350 OK")[op])
                elif op == "SITE":
                    assert arg.startswith("PS5W")
                    site.append(1)
                    reply("502 Not implemented")
                elif op == "EPSV":
                    listener = socket.create_server(("127.0.0.1",0))
                    listener.settimeout(10)
                    reply(f"229 Passive (|||{listener.getsockname()[1]}|)")
                elif op == "STOR":
                    assert arg in {"probe", "slot.bin.part", "one.part", "two.part", "wire.chk.part", "short.chk.part",
                                   "deny.chk.part", "unconfirmed.chk.part", "cancel.chk.part"}
                    data, _ = listener.accept()
                    listener.close()
                    with data:
                        data.settimeout(10)
                        if arg == "deny.chk.part":
                            reply("550 Denied")
                            continue
                        reply("150 Data")
                        with data.makefile("rb") as src:
                            blob = src.read()
                    if arg == "short.chk.part":
                        blob = blob[:-1]
                    if arg == "cancel.chk.part":
                        time.sleep(.025)
                    Path(arg).write_bytes(blob)
                    stored[arg] = (len(blob), self.client_address)
                    reply("451 Error" if arg == "unconfirmed.chk.part" else "226 Complete")
                else:
                    raise RuntimeError(op)
        except Exception as exc:
            errors.append(exc)
        finally:
            if listener:
                listener.close()

with socketserver.ThreadingTCPServer(("127.0.0.1",0), FTP) as server:
    # Confine both ports and the one-byte probe to this disposable harness.
    for name in ("ftp_writer.cpp", "prompt_cache_writer.cpp"):
        shutil.copyfile(app/name, name)
    original = (app/"ftp_writer.hpp").read_text()
    header = original.replace("= 2121;", f"= {server.server_address[1]};")
    header = header.replace("= 2123;", f"= {server.server_address[1]};")
    header = header.replace("/data/PS5LM/.ps5lm-ftp-check", "probe")
    assert '"probe"' in header and header.count(f"= {server.server_address[1]};") >= 2
    Path("ftp_writer.hpp").write_text(header)
    subprocess.run(["g++", "-std=c++20", "-O1", "-pthread", "-I.", "-I"+str(app),
                    "-I"+str(llama/"ggml/include"), "-I"+str(llama/"tools/server"),
                    ci/"wire.cpp", "ftp_writer.cpp", "prompt_cache_writer.cpp", "-o","wire"],check=True)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        subprocess.run(["./wire"], timeout=35, check=True)
    finally:
        server.shutdown()
        thread.join()
assert not errors, errors
assert site
assert len({stored[f][1] for f in ("one.part","two.part","slot.bin.part","wire.chk.part")})==4
assert stored["wire.chk.part"][0] == 1048576+25
assert stored["wire.chk.part"][1] != stored["slot.bin.part"][1]
assert stored["short.chk.part"][0] == 2 and stored["unconfirmed.chk.part"][0] == 3
