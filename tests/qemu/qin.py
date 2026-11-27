import json, socket, sys, time
s = socket.socket(socket.AF_UNIX); s.connect("qmp.sock"); s.recv(9999)
def c(x, a=None):
    m = {"execute": x}
    if a: m["arguments"] = a
    s.sendall((json.dumps(m) + "\n").encode()); time.sleep(0.3); return s.recv(99999).decode()
c("qmp_capabilities")
for arg in sys.argv[1:]:
    if arg.startswith("key:"):
        c("human-monitor-command", {"command-line": "sendkey " + arg[4:]})
    elif arg.startswith("wait:"):
        time.sleep(float(arg[5:]))
    elif arg.startswith("shot:"):
        c("screendump", {"filename": arg[5:]})
    elif arg.startswith("click:"):   # absolute tablet click at x,y in 0..32767
        x, y = arg[6:].split(",")
        c("input-send-event", {"events": [{"type": "abs", "data": {"axis": "x", "value": int(x)}},
                                          {"type": "abs", "data": {"axis": "y", "value": int(y)}}]})
        time.sleep(0.2)
        c("input-send-event", {"events": [{"type": "btn", "data": {"down": True, "button": "left"}}]})
        time.sleep(0.15)
        c("input-send-event", {"events": [{"type": "btn", "data": {"down": False, "button": "left"}}]})
