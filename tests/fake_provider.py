"""A pretend IPTV provider: Xtream API, live MPEG-TS at real speed, catch-up, and a kill switch."""
import json,sys,time,threading,os,select,socket,zlib,struct,gzip,subprocess
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs
T0=time.time();keys=[];closed=[0];films=[0];film_bytes=[0];agents={};PORT=int(sys.argv[1]);OLD='old' in sys.argv;dead=set();frozen=set();open_n={};peak=[0];lock=threading.Lock();log=[]
D=os.path.dirname(os.path.abspath(__file__))
CH=[dict(num=1,name="PT: RTP 1 FHD",stream_type="live",stream_id=101,stream_icon="http://127.0.0.1:%d/logo/1.png"%PORT,epg_channel_id="rtp1.pt",category_id="1",tv_archive=1,tv_archive_duration="3"),
    dict(num=2,name="PT: RTP1 HD",stream_type="live",stream_id="102",stream_icon="",epg_channel_id=None,category_id=1,tv_archive=0,tv_archive_duration=0),
    dict(num=3,name="PT: SIC HD",stream_type="live",stream_id=103,stream_icon=None,epg_channel_id="sic.pt",category_id="1",tv_archive=0,tv_archive_duration=0)]
if "smooth" in sys.argv:
    CH=[dict(num=k,name="PT: "+n,stream_type="live",stream_id=i,stream_icon="",epg_channel_id="",category_id="1",tv_archive=0,tv_archive_duration=0) for k,(i,n) in enumerate((("104","Fifty"),("105","Interlaced"),("106","Long"),("107","Bursts")))]
# Another provider that uses the same guide id for a different channel.
if "other" in sys.argv:
    CH=[dict(num=k,name="PT: "+n,stream_type="live",stream_id=i,stream_icon="",epg_channel_id=e,category_id="1",tv_archive=0,tv_archive_duration=0) for k,(i,n,e) in enumerate((("201","TVI HD","rtp1.pt"),("202","SIC HD","sic.pt")))]
def png(r,g,b,w=120,h=90):
    k=lambda t,d:struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d))
    return b"\x89PNG\r\n\x1a\n"+k(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+k(b"IDAT",zlib.compress((b"\0"+bytes((r,g,b))*w)*h))+k(b"IEND",b"")
class H(BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def left(s):
        """Whether the player hung up. An encrypted connection can't be peeked at, but has nothing more to say either."""
        return select.select([s.connection],[],[],0)[0] and not s.connection.recv(1,*([] if "tls" in sys.argv else [socket.MSG_PEEK]))
    def j(s,o):
        b=json.dumps(o).encode();s.send_response(200);s.send_header("Content-Length",str(len(b)));s.end_headers();s.wfile.write(b)
    def do_GET(s):
        u=urlparse(s.path);q={k:v[0] for k,v in parse_qs(u.query).items()};p=u.path.strip("/").split("/")
        log.append(s.path)
        if p[0]=="ctl":
            i=p[2] if len(p)>2 else ""
            {"kill":lambda:dead.add(i),"revive":lambda:(dead.discard(i),frozen.discard(i)),"freeze":lambda:frozen.add(i),"stats":lambda:0}[p[1]]()
            return s.j(dict(films=films[0],film_bytes=film_bytes[0],open=open_n,peak=peak[0],log=log[-30:],agents=agents,keys=keys))
        if p[0]=="player_api.php":
            if q.get("username")=="late":return s.j({"user_info":{"auth":1,"status":"Expired"}})
            if q.get("password")!="pw":return s.j({"user_info":{"auth":0}})
            a=q.get("action")
            if not a:
                n=int(time.time());return s.j({"user_info":{"auth":1,"status":"Active","max_connections":"1"},"server_info":{"timezone":"Europe/Madrid","timestamp_now":n,"time_now":time.strftime("%Y-%m-%d %H:%M:%S",time.gmtime(n+3600))}})
            if a=="get_live_categories":return s.j([{"category_id":"1","category_name":"PT | Generalistas","parent_id":0}])
            if a=="get_live_streams":return s.j(CH)
            if a in("get_vod_categories","get_series_categories"):return s.j([{"category_id":"7","category_name":"Drama","parent_id":0}])
            if a=="get_vod_streams":return s.j([{"num":1,"name":"The MKV","stream_id":501,"container_extension":"mkv","category_id":"7","stream_icon":""},{"num":2,"name":"The MP4","stream_id":"502","container_extension":"mp4","category_id":"7"},{"num":3,"name":"Dolby","stream_id":503,"container_extension":"mkv","category_id":"7"},{"num":4,"name":"The AVI","stream_id":504,"container_extension":"avi","category_id":"7"},{"num":5,"name":"Xvid","stream_id":505,"container_extension":"avi","category_id":"7"},{"num":6,"name":"No Index","stream_id":506,"container_extension":"mkv","category_id":"7"}])
            if a=="get_series":return s.j([{"num":1,"name":"A Series","series_id":9,"category_id":"7"}])
            if a=="get_series_info":return s.j({"info":{},"episodes":{"1":[{"id":"501","episode_num":1,"title":"Pilot","container_extension":"mkv","season":1},{"id":"502","episode_num":"2","title":"Second","container_extension":"mp4","season":1}]}})
            return s.j({"epg_listings":[{"id":"9","title":"VGVsZWpvcm5hbA==","stream":q.get("stream_id")}]})
        if p[0]=="list.m3u" and "boxed" in sys.argv:
            s.send_response(200);s.end_headers();s.wfile.write(b"#EXTM3U\n#EXTINF:-1,Boxed One FHD\nhttp://127.0.0.1:%d/mp4/live.m3u8\n"%PORT);return
        if p[0]=="list.m3u":
            b=("#EXTM3U url-tvg=\"http://127.0.0.1:%d/guide.xml.gz\"\n"%PORT+"#EXTINF:-1 tvg-id=\"h\" tvg-logo=\"http://127.0.0.1:%d/logo/1.png\" group-title=\"Web\",HLS One\n#EXTVLCOPT:http-user-agent=Special/1\nhttp://127.0.0.1:%d/hls/master.m3u8\n"%(PORT,PORT)
               # The same channel as fragmented MP4 and as MPEG-TS, and one that sends its sound apart.
               +"".join("#EXTINF:-1 group-title=\"Web\",%s\nhttp://127.0.0.1:%d/%s\n"%(n,PORT,u) for n,u in (("Boxed One FHD","mp4/live.m3u8"),("Boxed One HD","hls/live.m3u8"),("Split One","mp4/master.m3u8"),("Locked Box","mp4/shut.m3u8")))).encode()
            s.send_response(200);s.end_headers();s.wfile.write(b);return
        if p[0]=="logo":b=png(30,120,200);s.send_response(200);s.send_header("Content-Length",str(len(b)));s.end_headers();s.wfile.write(b);return
        if p[0]=="guide.xml.gz":
            n=int(time.time())//1800*1800;z=lambda t:time.strftime("%Y%m%d%H%M%S +0000",time.gmtime(t))
            b=gzip.compress(('<tv><channel id="77"><display-name>HLS One HD</display-name></channel>'+"".join('<programme start="%s" stop="%s" channel="77"><title>From the guide %d</title></programme>'%(z(n+k*1800),z(n+k*1800+1800),k) for k in range(-40,40))+"</tv>").encode())
            s.send_response(200);s.end_headers();s.wfile.write(b);return
        if p[0]=="locked.m3u":
            b="#EXTM3U\n"+"".join("#EXTINF:-1 group-title=\"Web\",%s One\n#EXTVLCOPT:http-user-agent=Special/1\n#EXTVLCOPT:http-referrer=http://ref/\nhttp://127.0.0.1:%d/%s/live.m3u8\n"%(n,PORT,d) for n,d in(("Locked","locked"),("Sealed","sealed")))
            s.send_response(200);s.end_headers();s.wfile.write(b.encode());return
        if p[0]=="sealed":s.send_response(200);s.end_headers();s.wfile.write(b"#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXT-X-KEY:METHOD=SAMPLE-AES,URI=\"skd://x\",KEYFORMAT=\"com.apple.streamingkeydelivery\"\n#EXTINF:4,\na.ts\n");return
        if p[0]=="locked":
            # A new key every other piece. Even keys come with a starting block, odd ones leave it to the piece's number.
            n=int((time.time()-T0)/4)+1000;key=lambda k:bytes([k%251]*16);iv=lambda m:bytes([9]*15+[m//2%251]) if m//2%2==0 else m.to_bytes(16,"big")
            if p[1]=="live.m3u8":b=("#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXT-X-MEDIA-SEQUENCE:%d\n"%n+"".join('#EXT-X-KEY:METHOD=AES-128,URI="key?n=%d,x"%s\n#EXTINF:4,\nseg%d.ts\n'%(m//2,",IV=0x"+iv(m).hex() if m//2%2==0 else "",m) for m in range(n,n+5))).encode()
            elif p[1]=="key":
                k=int(q["n"].split(",")[0]);keys.append((k,s.headers.get("User-Agent"),s.headers.get("Referer")));b=key(k)
            else:
                m=int(p[1][3:-3]);b=subprocess.run(["openssl","enc","-aes-128-cbc","-K",key(m//2).hex(),"-iv",iv(m).hex()],input=open(D+"/hls%03d.ts"%(m%60),"rb").read(),capture_output=True,check=True).stdout
            s.send_response(200);s.end_headers();s.wfile.write(b);return
        if p[0]=="hls":
            agents[p[1]]=s.headers.get("User-Agent")
            n=int((time.time()-T0)/4)
            if p[1]=="master.m3u8":b=b"#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=10\nbad.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=99\nlive.m3u8\n"
            elif p[1]=="live.m3u8":b=("#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXT-X-MEDIA-SEQUENCE:%d\n"%n+"".join("#EXTINF:4,\nseg%d.ts\n"%(n+k) for k in range(5))).encode()
            else:
                k=int(p[1][3:-3])%60;b=open(D+"/hls%03d.ts"%k,"rb").read()
            s.send_response(200);s.end_headers();s.wfile.write(b);return
        if p[0]=="mp4":
            if p[0] in dead:s.send_response(404);s.end_headers();return
            n=int((time.time()-T0)/4);k=p[1].split(".")[0]
            if k=="master":b=b'#EXTM3U\n#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="a",NAME="x",DEFAULT=YES,URI="sound.m3u8"\n#EXT-X-STREAM-INF:BANDWIDTH=9,AUDIO="a"\npicture.m3u8\n'
            elif k=="shut":b=("#EXTM3U\n#EXT-X-TARGETDURATION:4\n#EXT-X-MEDIA-SEQUENCE:%d\n#EXT-X-KEY:METHOD=AES-128,URI=\"key\",IV=0x%s\n#EXT-X-MAP:URI=\"shut_live_init.mp4\"\n#EXT-X-KEY:METHOD=AES-128,URI=\"key\"\n"%(n,"07"*16)+"".join("#EXTINF:4,\nshut_live_%d.m4s\n"%(n+j) for j in range(5))).encode()
            elif k=="key":b=b"k"*16
            elif k.startswith("shut_"):
                f=k[5:];m=0 if f=="live_init" else int(f[5:]);src=D+("/live_init.mp4" if f=="live_init" else "/live_%03d.m4s"%(m%60))
                b=subprocess.run(["openssl","enc","-aes-128-cbc","-K",(b"k"*16).hex(),"-iv","07"*16 if f=="live_init" else m.to_bytes(16,"big").hex()],input=open(src,"rb").read(),capture_output=True,check=True).stdout
            elif p[1].endswith(".m3u8"):b=("#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-TARGETDURATION:4\n#EXT-X-MEDIA-SEQUENCE:%d\n#EXT-X-MAP:URI=\"%s_init.mp4\"\n"%(n,k)+"".join("#EXTINF:4,\n%s_%d.m4s\n"%(k,n+j) for j in range(5))).encode()
            elif k.endswith("_init"):b=open(D+"/%s.mp4"%k,"rb").read()
            else:b=open(D+"/%s_%03d.m4s"%(k.split("_")[0],int(k.split("_")[1])%60),"rb").read()
            s.send_response(200);s.end_headers();s.wfile.write(b);return
        if p[0]=="xmltv.php":
            if "guide" in dead:s.send_response(500);s.end_headers();return
            s.send_response(200);s.end_headers();
            n=int(time.time());z=lambda t:time.strftime("%Y%m%d%H%M%S +0000",time.gmtime(t));m=1800
            t0=n//m*m;s.wfile.write(b'<?xml version="1.0"?><tv>')
            for c in("rtp1.pt","SIC.pt","other"):
                for k in range(-20,20):
                    name={-1:"Before &amp; After",0:"Telejornal",1:"Next Up"}.get(k,"Show %d"%k)
                    if "other" in sys.argv:name="Other & "+name
                    s.wfile.write(('<programme start="%s" stop="%s" channel="%s"><title lang="pt">%s</title><desc>x</desc></programme>'%(z(t0+k*m),z(t0+k*m+m),c,name)).encode())
                # A guide that stops in the middle of a programme.
                if "guide" in frozen:s.wfile.write(b'<programme start="2026');return
            s.wfile.write(b"</tv>");return
        if p[0] in("movie","series"):
            f=D+"/f"+p[-1].split(".")[0][-1]+"."+p[-1].split(".")[1]
            if sum(open_n.values())>=1 or time.time()-closed[0]<.5:log.append('refused');s.send_response(403);s.end_headers();return
            size=os.path.getsize(f);r=s.headers.get("Range");at=int(r[6:].split("-")[0]) if r else 0
            s.send_response(206 if r else 200);s.send_header("Content-Length",str(size-at))
            if r:s.send_header("Content-Range","bytes %d-%d/%d"%(at,size-1,size))
            s.end_headers()
            with lock:films[0]+=1;open_n["film"]=open_n.get("film",0)+1;peak[0]=max(peak[0],sum(open_n.values()))
            try:
                with open(f,"rb") as h:
                    h.seek(at)
                    while 1:
                        if s.left():break
                        d=h.read(65536)
                        if not d:break
                        s.wfile.write(d);film_bytes[0]+=len(d)
                        if "slow" in frozen:time.sleep(.02)
            except OSError:pass
            finally:
                with lock:open_n["film"]-=1;closed[0]=time.time()
            return
        if p[0]=="streaming":p=["timeshift",q["start"],q["stream"]+".ts"]
        if p[0] in("live","timeshift"):
            if p[0]=="live" and p[1]!="r":
                s.send_response(302);s.send_header("Location","/live/r/"+p[-1]);s.end_headers();return
            i=p[-1].split(".")[0]
            if p[0]=="timeshift" and len(p)>3 and OLD:s.send_response(200);s.end_headers();s.wfile.write(b"<html>not here</html>"*20);return
            if i in dead:s.send_response(404);s.end_headers();return
            # One connection only, and like real panels it is slow to notice that the last one closed.
            if sum(open_n.values())>=1 or time.time()-closed[0]<1.5:log.append('refused');s.send_response(403);s.end_headers();return
            f=open(D+{"102":"/b.ts","104":"/p50.ts","105":"/i25.ts","106":"/long.ts"}.get(i,"/a.ts"),"rb")
            s.send_response(200);s.send_header("Content-Type","video/mp2t");s.end_headers()
            with lock:open_n[i]=open_n.get(i,0)+1;peak[0]=max(peak[0],sum(open_n.values()))
            size=os.path.getsize(f.name);rate=size/(60 if i in("104","105","106") else 300);sent=0;t=time.time()
            try:
                while i not in dead:
                    if s.left():break
                    if i in frozen:time.sleep(.1);continue
                    want=time.time()-t+1
                    if i=="107" and want>8:want=want//5*5 # comes in lumps, as over a poor connection
                    want*=rate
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
# Python looks its own name up before it listens, which can take half a minute on GitHub's Macs.
socket.getfqdn=lambda name="":name or "localhost"
server=ThreadingHTTPServer(("127.0.0.1",PORT),H)
if "tls" in sys.argv:
    import ssl
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(D+"/cert.pem",D+"/key.pem")
    server.socket=tls.wrap_socket(server.socket,server_side=True,do_handshake_on_connect=False)
server.serve_forever()
