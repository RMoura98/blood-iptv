"""Opens the real app on channels in HEVC and MPEG-2, and on one that changes format half-way.
Usage: python3 tests/formats.py path/to/app-binary shots. Mac or Windows; needs ffmpeg. Under two minutes."""
import http.server,json,os,re,socket,subprocess as S,sys,tempfile,threading,time
exe,shots=map(os.path.abspath,sys.argv[1:3]);W=tempfile.mkdtemp();os.makedirs(shots,exist_ok=True);mac=sys.platform=="darwin";dead=set();P=19031
def make(n,src,*c):return S.Popen(["ffmpeg","-v","error","-y","-f","lavfi","-i",src+"=s=1280x720:r=25,format=yuv420p","-f","lavfi","-i","sine=r=48000","-t","60",*c,"-g","50","-f","mpegts",f"{W}/{n}.ts"])
X265=["-c:v","libx265","-preset","ultrafast","-x265-params","log-level=error:keyint=50:min-keyint=50:repeat-headers=1"]
jobs=[make("hevcmp2","testsrc2",*X265,"-c:a","mp2"),make("hevc","testsrc2",*X265,"-c:a","aac"),
      make("h264","smptebars","-c:v","libx264","-preset","ultrafast","-c:a","aac"),make("mpeg2","testsrc2","-c:v","mpeg2video","-b:v","5M","-c:a","mp2")]
if any(j.wait() for j in jobs):sys.exit("ffmpeg failed")
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def do_GET(s):
        case,name=s.path.strip("/").split("/");s.send_response(404 if s.path in dead else 200);s.end_headers()
        if s.path in dead:return
        if name=="list.m3u":
            for q,f in CASES[case]:s.wfile.write(f"#EXTINF:-1,PT: {case.upper()} {q}\nhttp://127.0.0.1:{P}/{case}/{f}.ts\n".encode())
            return
        d=open(f"{W}/{name}","rb").read();n=len(d)//600
        try:
            for k in range(600):
                if s.path in dead:break
                s.wfile.write(d[k*n:k*n+n]);time.sleep(.1 if k>30 else 0)
        except OSError:pass
CASES={"hevc":[("FHD","hevc")],"mptwo":[("FHD","hevcmp2")],"mpeg":[("FHD","mpeg2")],"spare":[("FHD","mpeg2"),("HD","h264")],"change":[("FHD","hevc"),("HD","h264")]}
socket.getfqdn=lambda name="":name or "localhost" # a slow lookup on some Macs
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1",P),H).serve_forever,daemon=True).start()
def shot(n):
    if mac:S.run(["screencapture","-x",f"{shots}/{n}.png"]);return
    from PIL import ImageGrab
    try:ImageGrab.grab().save(f"{shots}/{n}.png")
    except OSError as e:print("no screenshot",e)
bad=0
def ok(n,c,x=""):
    global bad;print(("PASS " if c else "FAIL ")+n,x,flush=True);bad+=not c
out={}
for case in CASES:
    home=f"{W}/{case}";os.makedirs(home)
    json.dump({"port":8080,"username":"x","password":"y","buffer_dir":".","providers":[{"name":"T","kind":"m3u","url":f"http://127.0.0.1:{P}/{case}/list.m3u"}]},open(home+"/settings.json","w"))
    log=f"{shots}/format-{case}.log"
    a=S.Popen([exe],env=dict(os.environ,BLOOD_IPTV_HOME=home,BLOOD_IPTV_AUTOPLAY="1"),stderr=open(log,"w"),stdout=S.DEVNULL)
    time.sleep(14)
    # A slow machine can need longer to turn one copy down and open the next.
    for _ in range(20):
        if case not in("spare","change") or "picture after" in open(log,encoding="utf-8",errors="replace").read():break
        time.sleep(1)
    shot(f"60-{case}")
    if case=="change":dead.add("/change/hevc.ts");time.sleep(20);shot("61-changed")
    ok(f"{case}: the app is running",a.poll() is None);a.kill();a.wait();out[case]=open(log,encoding="utf-8",errors="replace").read();print(out[case])
picture=lambda c:"picture after" in out[c]
can="HEVC Video Extensions" not in out["hevc"]
ok("macOS takes HEVC",can or not mac)
ok("HEVC plays, or the app says what it needs",picture("hevc")==can,"plays" if can else "no decoder here")
print("HEVC with MP2 sound:","plays" if picture("mptwo") else "does not play",flush=True)
ok("MPEG-2 on its own is turned down with a reason","it sends MPEG-2 video" in out["mpeg"] and not picture("mpeg"))
ok("MPEG-2 gives way to another copy","playing PT: SPARE HD" in out["spare"] and picture("spare"))
ok("a channel can change from HEVC to H.264",picture("change") and "stuck" not in out["change"] and "player: " not in out["change"])
sys.exit(bool(bad))
