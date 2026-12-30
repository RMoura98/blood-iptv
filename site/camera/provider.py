"""A pretend Xtream provider with invented channels, for the screenshots on the website. Usage: provider.py <port> <folder>"""
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from xml.sax.saxutils import escape

PORT, DIR = int(sys.argv[1]), sys.argv[2]
P = json.load(open(DIR + "/channels.json"))
dead = set()
streams = []
for i, ch in enumerate(P["channels"]):
    for k, copy in enumerate(ch["copies"]):
        streams.append(dict(num=len(streams) + 1, name="UK: %s %s" % (ch["name"], copy), stream_type="live", stream_id=1000 + i * 10 + k,
            stream_icon="http://127.0.0.1:%d/logo/%d.png" % (PORT, i), epg_channel_id="c%d" % i, category_id=str(1 + i % 3),
            tv_archive=int(ch.get("archive", False)), tv_archive_duration=3))

def guide():
    z = lambda t: time.strftime("%Y%m%d%H%M%S +0000", time.gmtime(t))
    now = int(time.time())
    out = ['<?xml version="1.0"?><tv>']
    for i, ch in enumerate(P["channels"]):
        lengths = [6600, 1800, 2700, 3600, 1800] if i == 0 else [3600, 1800, 2700]
        t, k = now // 1800 * 1800 - (3600 if i % 2 == 0 else 1800), 0
        while t < now + 86400:
            d = lengths[k % len(lengths)]
            out.append('<programme start="%s" stop="%s" channel="c%d"><title>%s</title></programme>' % (z(t), z(t + d), i, escape(ch["shows"][k % len(ch["shows"])])))
            t, k = t + d, k + 1
        t, k = now // 1800 * 1800 - (3600 if i % 2 == 0 else 1800), 1
        while t > now - 86400:
            d = lengths[k % len(lengths)]
            out.append('<programme start="%s" stop="%s" channel="c%d"><title>%s</title></programme>' % (z(t - d), z(t), i, escape(ch["shows"][-k % len(ch["shows"])])))
            t, k = t - d, k + 1
    return ("".join(out) + "</tv>").encode()

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, kind="application/json"):
        self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; p = u.path.strip("/").split("/")
        j = lambda o: self.send(json.dumps(o).encode())
        try:
            if p[0] == "kill": dead.add(int(p[1])); return j({})
            if p[0] == "revive": dead.clear(); return j({})
            if p[0] == "logo": return self.send(open("%s/logo%s" % (DIR, p[1]), "rb").read(), "image/png")
            if p[0] == "xmltv.php": return self.send(guide(), "text/xml")
            if p[0] == "player_api.php":
                a, n = q.get("action"), int(time.time())
                if not a: return j({"user_info": {"auth": 1, "status": "Active", "max_connections": "2"}, "server_info": {"timezone": "UTC", "timestamp_now": n, "time_now": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(n))}})
                if a == "get_live_categories": return j([{"category_id": str(k + 1), "category_name": c, "parent_id": 0} for k, c in enumerate(["UK | Sport", "UK | Family", "UK | Documentaries"])])
                if a == "get_live_streams": return j(streams)
                if a in ("get_vod_categories", "get_series_categories"): return j([{"category_id": "7", "category_name": "Drama", "parent_id": 0}])
                if a == "get_vod_streams": return j([{"num": k + 1, "name": f, "stream_id": 500 + k, "container_extension": "mp4", "category_id": "7", "stream_icon": ""} for k, f in enumerate(P["films"])])
                if a == "get_series": return j([{"num": k + 1, "name": s, "series_id": 9 + k, "category_id": "7"} for k, s in enumerate(P["series"])])
                if a == "get_series_info": return j({"info": {}, "episodes": {"1": [{"id": str(600 + k), "episode_num": k + 1, "title": t, "container_extension": "mp4", "season": 1} for k, t in enumerate(["Slack Water", "The Ledger", "Fog Signal", "Low Tide"])]}})
                return j({"epg_listings": []})
            if p[0] in ("movie", "series"): return self.film()
            if p[0] in ("live", "timeshift", "streaming"):
                sid = int((q.get("stream") or p[-1]).split(".")[0])
                if sid in dead: self.send_response(404); self.end_headers(); return
                return self.live(sid)
            self.send_response(404); self.end_headers()
        except OSError: pass
    def live(self, sid):
        path = "%s/%s.ts" % (DIR, P["channels"][(sid - 1000) // 10]["scene"]); rate = os.path.getsize(path) / 600; sent, t = 0, time.time()
        self.send_response(200); self.send_header("Content-Type", "video/mp2t"); self.end_headers()
        with open(path, "rb") as f:
            while sid not in dead:
                if sent < (time.time() - t + 1) * rate:
                    d = f.read(18800)
                    if not d: return
                    self.wfile.write(d); sent += len(d)
                else: time.sleep(.05)
    def film(self):
        path = DIR + "/film.mp4"; size = os.path.getsize(path); r = self.headers.get("Range"); at = int(r[6:].split("-")[0]) if r else 0
        end = int(r[6:].split("-")[1] or size - 1) if r else size - 1
        self.send_response(206 if r else 200); self.send_header("Content-Length", str(end + 1 - at)); self.send_header("Accept-Ranges", "bytes")
        if r: self.send_header("Content-Range", "bytes %d-%d/%d" % (at, end, size))
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(at); left = end + 1 - at
            while left > 0:
                d = f.read(min(65536, left))
                if not d: return
                self.wfile.write(d); left -= len(d)

ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
