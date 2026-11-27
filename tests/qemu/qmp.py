import json, socket, sys
def cmd(sock, c, args=None):
    m = {"execute": c}
    if args: m["arguments"] = args
    sock.sendall((json.dumps(m) + "\n").encode())
    buf = b""
    while True:
        buf += sock.recv(65536)
        for ln in buf.split(b"\n"):
            if ln.strip():
                d = json.loads(ln)
                if "return" in d or "error" in d:
                    return d
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1])
s.recv(65536); cmd(s, "qmp_capabilities")
if sys.argv[2] == "shot":
    print(cmd(s, "screendump", {"filename": sys.argv[3]}))
elif sys.argv[2] == "key":
    print(cmd(s, "human-monitor-command", {"command-line": "sendkey " + sys.argv[3]}))
elif sys.argv[2] == "quit":
    cmd(s, "quit")
