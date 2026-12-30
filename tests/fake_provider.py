"""A pretend IPTV provider: Xtream API, live MPEG-TS at real speed, catch-up, and a kill switch."""
import json,sys,time,threading,os,select,socket
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs
T0=time.time();closed=[0];agents={};PORT=int(sys.argv[1]);OLD='old' in sys.argv;dead=set();frozen=set();open_n={};peak=[0];lock=threading.Lock();log=[]
D=os.path.dirname(os.path.abspath(__file__))
CH=[dict(num=1,name="PT: RTP 1 FHD",stream_type="live",stream_id=101,stream_icon="http://x/r.png",epg_channel_id="rtp1.pt",category_id="1",tv_archive=1,tv_archive_duration="3"),
    dict(num=2,name="PT: RTP1 HD",stream_type="live",stream_id="102",stream_icon="",epg_channel_id=None,category_id=1,tv_archive=0,tv_archive_duration=0),
    dict(num=3,name="PT: SIC HD",stream_type="live",stream_id=103,stream_icon=None,epg_channel_id="sic.pt",category_id="1",tv_archive=0,tv_archive_duration=0)]
class H(BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def j(s,o):
        b=json.dumps(o).encode();s.send_response(200);s.send_header("Content-Length",str(len(b)));s.end_headers();s.wfile.write(b)
    def do_GET(s):
        u=urlparse(s.path);q={k:v[0] for k,v in parse_qs(u.query).items()};p=u.path.strip("/").split("/")
        log.append(s.path)
        if p[0]=="ctl":
            i=p[2] if len(p)>2 else ""
            {"kill":lambda:dead.add(i),"revive":lambda:(dead.discard(i),frozen.discard(i)),"freeze":lambda:frozen.add(i),"stats":lambda:0}[p[1]]()
            return s.j(dict(open=open_n,peak=peak[0],log=log[-30:],agents=agents))
        if p[0]=="player_api.php":
            if q.get("username")=="late":return s.j({"user_info":{"auth":1,"status":"Expired"}})
            if q.get("password")!="pw":return s.j({"user_info":{"auth":0}})
            a=q.get("action")
            if not a:
                n=int(time.time());return s.j({"user_info":{"auth":1,"status":"Active","max_connections":"1"},"server_info":{"timezone":"Europe/Madrid","timestamp_now":n,"time_now":time.strftime("%Y-%m-%d %H:%M:%S",time.gmtime(n+3600))}})
            if a=="get_live_categories":return s.j([{"category_id":"1","category_name":"PT | Generalistas","parent_id":0}])
            if a=="get_live_streams":return s.j(CH)
            return s.j({"epg_listings":[{"id":"9","title":"VGVsZWpvcm5hbA==","stream":q.get("stream_id")}]})
        if p[0]=="list.m3u":
            b=("#EXTM3U\n#EXTINF:-1 tvg-id=\"h\" group-title=\"Web\",HLS One\n#EXTVLCOPT:http-user-agent=Special/1\nhttp://127.0.0.1:%d/hls/master.m3u8\n"%PORT).encode()
            s.send_response(200);s.end_headers();s.wfile.write(b);return
        if p[0]=="hls":
            agents[p[1]]=s.headers.get("User-Agent")
            n=int((time.time()-T0)/4)
            if p[1]=="master.m3u8":b=b"#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=10\nbad.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=99\nlive.m3u8\n"
            elif p[1]=="live.m3u8":b=("#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXT-X-MEDIA-SEQUENCE:%d\n"%n+"".join("#EXTINF:4,\nseg%d.ts\n"%(n+k) for k in range(5))).encode()
            else:
                k=int(p[1][3:-3])%60;b=open(D+"/hls%03d.ts"%k,"rb").read()
            s.send_response(200);s.end_headers();s.wfile.write(b);return
        if p[0]=="xmltv.php":
            s.send_response(200);s.end_headers();s.wfile.write(b"<tv></tv>");return
        if p[0]=="streaming":p=["timeshift",q["start"],q["stream"]+".ts"]
        if p[0] in("live","timeshift"):
            if p[0]=="live" and p[1]!="r":
                s.send_response(302);s.send_header("Location","/live/r/"+p[-1]);s.end_headers();return
            i=p[-1].split(".")[0]
            if p[0]=="timeshift" and len(p)>3 and OLD:s.send_response(200);s.end_headers();s.wfile.write(b"<html>not here</html>"*20);return
            if i in dead:s.send_response(404);s.end_headers();return
            # One connection only, and like real panels it is slow to notice that the last one closed.
            if sum(open_n.values())>=1 or time.time()-closed[0]<1.5:log.append('refused');s.send_response(403);s.end_headers();return
            f=open(D+("/b.ts" if i=="102" else "/a.ts"),"rb")
            s.send_response(200);s.send_header("Content-Type","video/mp2t");s.end_headers()
            with lock:open_n[i]=open_n.get(i,0)+1;peak[0]=max(peak[0],sum(open_n.values()))
            size=os.path.getsize(f.name);rate=size/300;sent=0;t=time.time()
            try:
                while i not in dead:
                    if select.select([s.connection],[],[],0)[0] and not s.connection.recv(1,socket.MSG_PEEK):break
                    if i in frozen:time.sleep(.1);continue
                    want=(time.time()-t+1)*rate
                    if sent<want:
                        d=f.read(18800)
                        if not d:break
                        s.wfile.write(d);sent+=len(d)
                    else:time.sleep(.05)
            except OSError:pass
            finally:
                with lock:open_n[i]-=1;closed[0]=time.time()
            return
        s.send_response(404);s.end_headers()
ThreadingHTTPServer(("127.0.0.1",PORT),H).serve_forever()
