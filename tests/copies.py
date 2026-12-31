#!/usr/bin/env python3
"""Checks that the copy with the most picture data is played first. Usage: python3 tests/copies.py path/to/blood-iptv
The pretend "FHD" copy carries far less than the "HD" one. Needs ffmpeg."""
import json,os,socket,subprocess,sys,tempfile,time,urllib.request
BIN=os.path.abspath(sys.argv[1]);HERE=os.path.dirname(os.path.abspath(__file__));W=tempfile.mkdtemp();fails=0
P,PB=19021,18121;A="username=home&password=tv";B=f"http://127.0.0.1:{PB}"
def ok(name,cond,extra=""):
    global fails;print(("PASS " if cond else "FAIL ")+name,extra,flush=True);fails+=not cond
def get(u):return urllib.request.urlopen(u,timeout=30).read()
def until(f,t=30):
    e=time.time()+t
    while time.time()<e:
        if f():return True
        time.sleep(.2)
    return False
up=lambda p:until(lambda:not socket.socket().connect_ex(("127.0.0.1",p)))
# a.ts is played by the FHD copy (101) and b.ts by the HD one (102). Padding must not count as picture.
for n,rate,mux in(("a","500k",["-muxrate","9M"]),("b","5M",[])):
    subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","testsrc2=s=640x360:r=25,format=yuv420p,noise=alls=60:allf=t","-f","lavfi","-i","sine","-t","300","-c:v","libx264","-preset","ultrafast","-g","50","-b:v",rate,"-maxrate",rate,"-bufsize",rate,"-c:a","aac",*mux,"-f","mpegts",f"{W}/{n}.ts"],check=True)
open(f"{W}/fake.py","w").write(open(f"{HERE}/fake_provider.py").read())
json.dump({"port":PB,"username":"home","password":"tv","country":"PT","buffer_dir":W,"providers":[{"url":f"http://127.0.0.1:{P}","username":"bob","password":"pw"}]},open(f"{W}/c.json","w"))
fake=subprocess.Popen([sys.executable,f"{W}/fake.py",str(P)]);up(P);by=None
def start():
    global by
    # Like real providers, the pretend one is slow to notice that a connection closed.
    if by:by.kill();by.wait();time.sleep(3)
    by=subprocess.Popen([BIN,f"{W}/c.json"],stderr=open(f"{W}/log","a"));up(PB)
    return next(c["stream_id"] for c in json.loads(get(f"{B}/player_api.php?{A}&action=get_live_streams")) if c["name"]=="RTP 1")
def playing(i):
    get(f"{B}/live/home/tv/{i}.m3u8");return next(r["playing"] for r in json.loads(get(f"{B}/status?{A}"))["recording"] if r["id"]==i)
saved=f"{W}/blood-iptv-buffer/copies.json"
def known(n):
    """Kept on disk, with at least half a minute for each of `n` copies."""
    try:m=json.load(open(saved))
    except (OSError,ValueError):return False
    return len([x for x in m if x["ms"]>=30000])>=n
try:
    i=start();x=playing(i);ok("names decide at first","FHD" in x,x)
    ok("the copy is measured while it plays",until(lambda:known(1),80))
    m=json.load(open(saved))[0];ok("without counting padding",300<m["bits"]/m["ms"]<800,f"{m['bits']/m['ms']:.0f} kbit/s")
    ok("a copy doesn't change while it is watched","FHD" in playing(i))
    i=start();x=playing(i);ok("next time a weak FHD copy gives way, also after a restart","FHD" not in x,x)
    ok("the other copy is measured too",until(lambda:known(2),80))
    i=start();x=playing(i);ok("and stays, since it carries more","FHD" not in x,x)
    ok("never more than one connection",json.loads(get(f"http://127.0.0.1:{P}/ctl/stats/"))["peak"]==1)
    t=open(saved).read()+open(f"{W}/log").read();ok("no login is written down","bob" not in t and "pw" not in t)
finally:
    fake.kill()
    if by:by.kill()
sys.exit(bool(fails))
