#!/usr/bin/env python3
"""Checks live HEVC, rewrapped as MP4 for the app, against the stream it came from.
Usage: python3 tests/hevc.py path/to/blood-iptv. Needs ffmpeg with libx265. Takes under a minute."""
import json,os,re,socket,subprocess as S,sys,tempfile,time,urllib.request
BIN=os.path.abspath(sys.argv[1]);HERE=os.path.dirname(os.path.abspath(__file__));W=tempfile.mkdtemp();P,Q=19011,18095;fails=0
B=f"http://127.0.0.1:{Q}"
def ok(n,c,x=""):
    global fails;print(("PASS " if c else "FAIL ")+n,x,flush=True);fails+=not c
def get(p,t=30):
    try:
        with urllib.request.urlopen(B+p,timeout=t) as r:return r.status,r.read()
    except urllib.error.HTTPError as e:return e.code,e.read()
def ctl(c):return urllib.request.urlopen(f"http://127.0.0.1:{P}/ctl/{c}/").read()
SRC=["-f","lavfi","-i","testsrc2=s=640x360:r=25,format=yuv420p","-f","lavfi","-i","sine=440:r=48000","-t","75"]
X=["-c:v","libx265","-preset","ultrafast","-x265-params","log-level=error:keyint=50:min-keyint=50:bframes=3:repeat-headers=1"]
jobs=[S.Popen(["ffmpeg","-v","error","-y",*SRC,*v,"-c:a",a,*x,"-f","mpegts",f"{W}/{n}.ts"]) for n,v,a,x in(
    ("a",X,"aac",[]),("b",["-c:v","libx264","-preset","ultrafast","-g","50"],"aac",["-output_ts_offset","5000"]),
    # Dolby sound, and a clock that wraps ten seconds in.
    ("p50",X,"ac3",["-output_ts_offset","95433.7","-muxdelay","0"]),("i25",X,"mp2",[]))]
if any(j.wait() for j in jobs):sys.exit("ffmpeg failed")
def frames(f,sel):
    r=S.run(["ffmpeg","-v","error","-i",f,"-map",sel,"-f","framehash","-hash","md5","-"],capture_output=True,text=True)
    return [x.split(",")[-1].strip() for x in r.stdout.splitlines() if x and x[0]!="#"],r.stderr.strip()
def times(f,sel):
    r=S.run(["ffprobe","-v","error","-select_streams",sel,"-show_entries","packet=pts_time","-of","csv=p=0",f],capture_output=True,text=True)
    return sorted(float(x.strip(",")) for x in r.stdout.split() if x.strip(",") not in("","N/A"))
def inside(a,b):
    """Whether `a` is one unbroken stretch of `b`."""
    return bool(a) and any(b[i:i+len(a)]==a for i in range(len(b)-len(a)+1) if b[i]==a[0])
def snap(i,secs):
    """Takes what the app would get: every piece now in the playlist, and the same pieces as MPEG-TS."""
    e=time.time()+40
    while time.time()<e:
        s,b=get(f"/live/home/tv/{i}.m3u8?as=mac");t=b.decode()
        if s==200 and sum(map(float,re.findall(r"EXTINF:([\d.]+)",t)))>=secs:break
        time.sleep(.5)
    return t
def fetch(t,first=0,n=99):
    """Joins the pieces of the first stretch of HEVC, both ways."""
    m=re.search(r'MAP:URI="([^"]+\.mp4)"',t)[1];u=re.findall(r"^/.*\.m4s$",t.split(m,1)[1].split("#EXT-X-DISCONTINUITY")[0],re.M)[first:first+n]
    open(f"{W}/x.mp4","wb").write(get(m)[1]+b"".join(get(x)[1] for x in u));open(f"{W}/x.ts","wb").write(b"".join(get(x[:-3]+"ts")[1] for x in u));return u
open(f"{W}/fake.py","w").write(open(f"{HERE}/fake_provider.py").read().replace('"max_connections":"1"','"max_connections":"9"').replace("size/300","size/75").replace("sum(open_n.values())>=1","False"))
fake=S.Popen([sys.executable,f"{W}/fake.py",str(P)]);fake2=S.Popen([sys.executable,f"{W}/fake.py",str(P+1),"smooth"])
json.dump({"port":Q,"username":"home","password":"tv","country":"PT","buffer_dir":W,"providers":[{"url":f"http://127.0.0.1:{p}","username":"bob","password":"pw"} for p in(P,P+1)]},open(f"{W}/c.json","w"))
# The server stops when no provider answers at its start.
for p in(P,P+1):
    while socket.socket().connect_ex(("127.0.0.1",p)):time.sleep(.2)
by=S.Popen([BIN,f"{W}/c.json"],stderr=open(f"{W}/log","w"))
try:
    while socket.socket().connect_ex(("127.0.0.1",Q)):time.sleep(.2)
    ch={c["name"]:c["stream_id"] for c in json.loads(get("/player_api.php?username=home&password=tv&action=get_live_streams")[1])}
    for i in ch.values():get(f"/live/home/tv/{i}.m3u8?as=mac")
    t=snap(ch["RTP 1"],14);u=fetch(t)
    ok("HEVC goes to the app as MP4",len(u)>4 and "VERSION:7" in t and t.count("#EXT-X-MAP")==1,t[:300] if len(u)<5 else f"{len(u)} pieces")
    t2=get(f"/live/home/tv/{ch['RTP 1']}.m3u8")[1].decode();ok("and to other players as before",".m4s" not in t2 and "MAP" not in t2)
    v,e=frames(f"{W}/x.mp4","0:v");src,_=frames(f"{W}/a.ts","0:v");
    # A player that starts in the middle leaves out the pictures that lean on an earlier piece.
    ok("every picture is intact",0<=len(u)*50-len(v)<=3 and inside(v,src) and not e,f"{len(v)} pictures {e[:200]}")
    d=times(f"{W}/x.mp4","v");g=[b-a for a,b in zip(d,d[1:])];ok("at an even pace",max(g)<.0405 and min(g)>.0395,f"{min(g):.4f} to {max(g):.4f}")
    a,e=frames(f"{W}/x.mp4","0:a");d=times(f"{W}/x.mp4","a");g=[b-a for a,b in zip(d,d[1:])];ok("sound has no holes between pieces",len(a)>500 and max(g)<.0225 and min(g)>.020 and not e,f"{len(a)} frames, {min(g):.4f} to {max(g):.4f} {e[:200]}")
    x=lambda f:times(f,"v")[0]-times(f,"a")[0];lag=abs(times(f"{W}/x.mp4","v")[0]-times(f"{W}/x.ts","v")[0]);ok("times match the original",lag<.001,f"{lag:.4f}")
    fetch(t,3,2);v,e=frames(f"{W}/x.mp4","0:v");ok("rewinding to the middle works",97<=len(v)<=100 and inside(v,src) and not e,f"{len(v)} pictures {e[:200]}")
    t=snap(ch["Fifty"],16);u=fetch(t);d=times(f"{W}/x.mp4","v");g=[b-a for a,b in zip(d,d[1:])];v,e=frames(f"{W}/x.mp4","0:v")
    ok("the clock may wrap",d[-1]>95444 and d[0]<95443 and max(g)<.0405 and not e,f"{d[0]:.1f} to {d[-1]:.1f}, biggest step {max(g):.4f} {e[:200]}")
    a,e=frames(f"{W}/x.mp4","0:a");d=times(f"{W}/x.mp4","a");g=[b-a for a,b in zip(d,d[1:])];ok("Dolby sound",len(a)>350 and max(g)<.0325 and not e,f"{len(a)} frames, biggest step {max(g):.4f} {e[:200]}")
    fetch(snap(ch["Interlaced"],10));a,e=frames(f"{W}/x.mp4","0:a");d=times(f"{W}/x.mp4","a");g=[b-a for a,b in zip(d,d[1:])];ok("MP2 sound",len(a)>300 and max(g)<.0245 and not e,f"{len(a)} frames, biggest step {max(g):.4f} {e[:200]}")
    urllib.request.urlopen(f"http://127.0.0.1:{P}/ctl/kill/101").read();e=time.time()+20
    while time.time()<e:
        t=get(f"/live/home/tv/{ch['RTP 1']}.m3u8?as=mac")[1].decode()
        if ".ts\n" in t:break
        time.sleep(.5)
    k=t.split("#EXT-X-DISCONTINUITY\n")[-1];ok("switching to an H.264 copy goes back to MPEG-TS",".m4s" in t and ".m4s" not in k and ".ts" in k,k[:200])
    ok("still running",by.poll() is None)
finally:
    for p in(fake,fake2,by):p.kill()
print("log:",f"{W}/log");sys.exit(bool(fails))
