import http.server,os,sys,time,re
from datetime import datetime,timezone,timedelta
D=sys.argv[1];born={}
class H(http.server.BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(s,*a):pass
    def do_GET(s):
        m=re.match(r"/(\w+)/(\w+)/(\w+)/i\.m3u8",s.path)
        if m:
            clip,kind,tag=m.groups();b=born.setdefault(s.path,time.time());n=20+int((time.time()-b)/2)
            first=max(0,n-24) if "slide" in kind else 0
            t=6 if "six" in kind else 2
            o=f"#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:{t}\n#EXT-X-MEDIA-SEQUENCE:{first}\n"
            if "event" in kind:o+="#EXT-X-PLAYLIST-TYPE:EVENT\n"
            if "vod" in kind:o+="#EXT-X-PLAYLIST-TYPE:VOD\n"
            if "start" in kind:o+="#EXT-X-START:TIME-OFFSET=-6\n"
            if "date" in kind:o+="#EXT-X-PROGRAM-DATE-TIME:"+(datetime.now(timezone.utc)-timedelta(seconds=2*(n-first))).isoformat()+"\n"
            for i in range(first,n):o+=f"#EXTINF:2.000,\n/{clip}/{i}.ts\n"
            if "end" in kind:o+="#EXT-X-ENDLIST\n"
            d=o.encode();t="application/vnd.apple.mpegurl"
        else:
            p=D+s.path
            if not os.path.exists(p):s.send_error(404);return
            d=open(p,"rb").read();t="video/mp2t"
        s.send_response(200);s.send_header("Content-Type",t);s.send_header("Content-Length",str(len(d)));s.end_headers();s.wfile.write(d)
http.server.ThreadingHTTPServer(("127.0.0.1",19100),H).serve_forever()
