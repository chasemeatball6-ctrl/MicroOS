"""Tube engine worker: a long-lived process that keeps yt-dlp imported.

Importing yt-dlp takes several seconds on a Pi Zero 2 W, so it is done once
here instead of for every request.  Protocol: one JSON object per line.

  in : {"id": 1, "op": "search", "q": "...", "n": 20}
  out: {"id": 1, "ok": true, "result": ...} | {"id": 1, "ok": false, "error": "..."}
       {"id": 1, "progress": 0.42}            (downloads only)

Requests run on a small thread pool so a slow stream lookup does not block
search results.  Started by microos.tube.engine; not meant to be run by hand.
"""
import json
import os
import shutil
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

ENGINE_DIRS = [d for d in os.environ.get("MOS_TUBE_PATH", "").split(os.pathsep) if d]
for d in reversed(ENGINE_DIRS):
    if os.path.isdir(d):
        sys.path.insert(0, d)

out_lock = threading.Lock()


def send(obj):
    with out_lock:
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()


try:
    import yt_dlp
    IMPORT_ERROR = None
except Exception as e:      # engine missing or broken: answer every request with the reason
    yt_dlp = None
    IMPORT_ERROR = "%s: %s" % (type(e).__name__, e)

CACHE = os.environ.get("MOS_TUBE_CACHE", "")


def base_opts(**kw):
    o = {"quiet": True, "no_warnings": True, "skip_download": True, "noprogress": True, "socket_timeout": 20}
    if CACHE:
        o["cachedir"] = CACHE
    if shutil.which("qjs"):
        o["js_runtimes"] = {"quickjs": {}}
    elif shutil.which("node"):
        o["js_runtimes"] = {"node": {}}
    o.update(kw)
    return o


def entry(e):
    """Normalise a yt-dlp (flat) entry into the small dict the app uses."""
    url = e.get("url") or e.get("webpage_url") or ""
    vid = e.get("id")
    if not vid or e.get("_type") == "playlist" or e.get("ie_key") == "YoutubeTab" or "/playlist" in url \
            or "/channel/" in url or len(vid) != 11:
        return None
    dur = e.get("duration")
    return {
        "id": vid,
        "title": e.get("title") or "",
        "channel": e.get("channel") or e.get("uploader") or "",
        "cid": e.get("channel_id") or "",
        "duration": int(dur) if dur else 0,
        "views": e.get("view_count") or 0,
        "ts": e.get("timestamp") or e.get("release_timestamp") or 0,
        "short": "/shorts/" in url,
        "live": e.get("live_status") in ("is_live", "is_upcoming"),
    }


def flat(url, n):
    with yt_dlp.YoutubeDL(base_opts(extract_flat="in_playlist", playlistend=n)) as y:
        r = y.extract_info(url, download=False)
    out = []
    for e in (r or {}).get("entries") or []:
        v = entry(e or {})
        if v:
            out.append(v)
    return out


def op_search(q, n=20, shorts=False, **_):
    n = max(1, min(int(n), 50))
    res = flat("ytsearch%d:%s" % (n, q + (" #shorts" if shorts else "")), n)
    if shorts:
        res = [v for v in res if v["short"] or (0 < v["duration"] <= 70)]
        for v in res:
            v["short"] = True
    return res


def op_tab(cid, tab="videos", n=20, **_):
    res = flat("https://www.youtube.com/channel/%s/%s" % (cid, tab), n)
    for v in res:
        if tab == "shorts":
            v["short"] = True
    return res


def fmt_for(height, audio):
    if audio:
        return "ba[ext=m4a]/ba"
    h = int(height)
    # H.264 (the Pi can hardware-decode it) at or below the chosen height, 30 fps max
    return ("bv*[vcodec^=avc1][height<=%d][fps<=30]+ba[ext=m4a]/bv*[vcodec^=avc1][height<=%d]+ba/"
            "b[vcodec^=avc1][height<=%d]/b[height<=%d]/b" % (h, h, h, h))


def op_resolve(vid, height=360, audio=False, **_):
    with yt_dlp.YoutubeDL(base_opts(format=fmt_for(height, audio))) as y:
        i = y.extract_info("https://www.youtube.com/watch?v=" + vid, download=False)
    fs = i.get("requested_formats") or [i]
    inputs = [f["url"] for f in fs]
    vf = next((f for f in fs if f.get("vcodec") not in (None, "none")), None)
    headers = {}
    for f in fs:
        headers.update(f.get("http_headers") or {})
    return {
        "id": vid, "title": i.get("title") or "", "channel": i.get("channel") or i.get("uploader") or "",
        "cid": i.get("channel_id") or "", "duration": int(i.get("duration") or 0), "views": i.get("view_count") or 0,
        "likes": i.get("like_count") or 0, "subs": i.get("channel_follower_count") or 0,
        "desc": (i.get("description") or "")[:4000], "date": i.get("upload_date") or "",
        "live": bool(i.get("is_live")), "inputs": inputs,
        "w": (vf or {}).get("width") or 0, "h": (vf or {}).get("height") or 0,
        "vcodec": (vf or {}).get("vcodec") or "", "ua": headers.get("User-Agent", ""),
        "tags": (i.get("tags") or [])[:12],
    }


def op_download(vid, outdir, height=480, rid=None, **_):
    def hook(d):
        if d.get("status") == "downloading":
            tot = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if tot:
                send({"id": rid, "progress": round(d.get("downloaded_bytes", 0) / float(tot), 3)})
    os.makedirs(outdir, exist_ok=True)
    opts = base_opts(skip_download=False, format=fmt_for(height, False), merge_output_format="mp4",
                     outtmpl=os.path.join(outdir, "%(title).80B [%(id)s].%(ext)s"), progress_hooks=[hook],
                     restrictfilenames=False, windowsfilenames=True)
    with yt_dlp.YoutubeDL(opts) as y:
        i = y.extract_info("https://www.youtube.com/watch?v=" + vid, download=True)
        return {"path": y.prepare_filename(i)}


def op_version(**_):
    return {"version": yt_dlp.version.__version__, "path": os.path.dirname(yt_dlp.__file__),
            "js": "quickjs" if shutil.which("qjs") else ("node" if shutil.which("node") else None)}


OPS = {"search": op_search, "tab": op_tab, "resolve": op_resolve, "download": op_download, "version": op_version}


def handle(req):
    rid = req.get("id")
    if yt_dlp is None:
        return send({"id": rid, "ok": False, "error": "engine-missing", "detail": IMPORT_ERROR})
    fn = OPS.get(req.get("op"))
    if not fn:
        return send({"id": rid, "ok": False, "error": "unknown op"})
    try:
        args = {k: v for k, v in req.items() if k not in ("id", "op")}
        send({"id": rid, "ok": True, "result": fn(rid=rid, **args)})
    except Exception as e:
        msg = str(e).replace("ERROR: ", "")
        send({"id": rid, "ok": False, "error": msg[:500]})


def main():
    pool = ThreadPoolExecutor(max_workers=3)
    send({"id": 0, "ok": True, "result": {"ready": yt_dlp is not None, "error": IMPORT_ERROR}})
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            continue
        pool.submit(handle, req)


if __name__ == "__main__":
    main()
