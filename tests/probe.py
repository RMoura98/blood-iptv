import http.client,http.server,json,os,re,subprocess as S,sys,tempfile,threading,time
srv,probe=map(os.path.abspath,sys.argv[1:]);w=tempfile.mkdtemp();here=os.path.dirname(os.path.abspath(__file__))
def ff(*a):S.run(["ffmpeg","-v","error","-y",*a],check=True)
for n in "ab":ff("-f","lavfi","-i","testsrc2=s=640x360:r=25,format=yuv420p","-f","lavfi","-i","sine","-t","30","-c:v","libx264","-preset","ultrafast","-g","50","-c:a","aac",f"{w}/{n}.ts")
def film(*a):ff("-f","lavfi","-i","testsrc2=s=1280x720:r=24,format=yuv420p","-f","lavfi","-i","sine=440:r=48000","-t","60","-c:v","libx264","-preset","ultrafast","-g","48","-bf","3",*a)
film("-c:a","aac",w+"/f1.mkv");film("-c:a","ac3",w+"/f3.mkv");ff("-i",w+"/f1.mkv","-c","copy",w+"/f2.mp4")
os.mkdir(w+"/ref");os.mkdir(w+"/fmp4")
ff("-i",w+"/f1.mkv","-c","copy","-hls_time","4","-hls_playlist_type","vod","-hls_segment_filename",w+"/ref/%d.ts",w+"/ref/x.m3u8")
ff("-i",w+"/f1.mkv","-c","copy","-hls_time","4","-hls_playlist_type","vod","-hls_segment_type","fmp4","-hls_segment_filename",w+"/fmp4/%d.m4s",w+"/fmp4/x.m3u8")
open(w+"/fake_provider.py","w").write(open(here+"/fake_provider.py").read())
json.dump({"port":8099,"username":"home","password":"tv","country":"PT","buffer_dir":w,"providers":[{"name":"T","kind":"xtream","url":"http://127.0.0.1:19001","username":"bob","password":"pw","max_connections":1}]},open(w+"/c.json","w"))
p=[S.Popen([sys.executable,w+"/fake_provider.py","19001"],stdout=S.DEVNULL,stderr=S.DEVNULL)];time.sleep(2);p.append(S.Popen([srv,w+"/c.json"],stderr=S.DEVNULL));time.sleep(6)
def up(path):
    c=http.client.HTTPConnection("127.0.0.1",8099,timeout=30);c.request("GET",path);r=c.getresponse();return r.status,dict(r.getheaders()),r.read()
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def do_GET(s):
        q=s.path
        if q.startswith("/files/"):
            f=w+q[6:];st,h,b=(200,{"Content-Type":"application/vnd.apple.mpegurl" if f.endswith("8") else "video/mp2t" if f.endswith(".ts") else "video/mp4"},open(f,"rb").read()) if os.path.exists(f) else (404,{},b"")
        elif q.startswith("/plain/"):
            st,h,b=up("/film/home/tv/"+q[7:]);b=re.sub(rb"\?a=0",b"",b) if q.endswith("8") else b
        else:st,h,b=up(q)
        print("   ",s.command,q,s.headers.get("Range"),st,h.get("Location",""),len(b),flush=True)
        s.send_response(st)
        for k in("Content-Type","Location"):
            if k in h:s.send_header(k,h[k])
        s.send_header("Content-Length",str(len(b)));s.end_headers()
        if s.command=="GET":
            try:s.wfile.write(b)
            except OSError:print("    gone",flush=True)
    do_HEAD=do_GET
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1",19100),H).serve_forever,daemon=True).start()
B="http://127.0.0.1:19100"
print(up("/movie/home/tv/501.mkv.m3u8?as=ts")[:2],up("/movie/home/tv/503.mkv.m3u8?as=ts")[:2],up("/film/home/tv/501/ts.m3u8")[2][:400])
for u in("/movie/home/tv/501.mkv.m3u8?as=ts","/film/home/tv/501/ts.m3u8?a=0","/plain/501/ts.m3u8","/files/ref/x.m3u8","/files/fmp4/x.m3u8","/film/home/tv/501/index.m3u8?a=0","/film/home/tv/501/0.ts","/files/ref/0.ts"):
    print("#####",u,flush=True);S.run([probe,B+u])
for x in p:x.kill()
