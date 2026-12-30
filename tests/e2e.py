#!/usr/bin/env python3
"""Runs a real Blood IPTV against pretend providers. Usage: python3 tests/e2e.py path/to/blood-iptv
Needs ffmpeg and ffprobe."""
import json,os,re,socket,subprocess,sys,tempfile,time,urllib.request,urllib.error,threading
BIN=os.path.abspath(sys.argv[1]);HERE=os.path.dirname(os.path.abspath(__file__));W=tempfile.mkdtemp()
P1,P2,PB=19001,19002,18090;B=f"http://127.0.0.1:{PB}";A="username=home&password=tv";fails=0
def sh(*a):subprocess.run(a,check=True)
def get(u,t=30):
    try:
        with urllib.request.urlopen(u,timeout=t) as r:return r.status,r.read()
    except urllib.error.HTTPError as e:return e.code,e.read()
def ctl(c,i="",p=P1):return json.loads(get(f"http://127.0.0.1:{p}/ctl/{c}/{i}")[1])
def status():return json.loads(get(f"{B}/status?{A}")[1])["recording"]
def rec(i):return next((r for r in status() if r["id"]==i),None)
def ok(name,cond,extra=""):
    global fails;print(("PASS " if cond else "FAIL ")+name,extra,flush=True);fails+=not cond
def until(f,t=20):
    e=time.time()+t
    while time.time()<e:
        if f():return True
        time.sleep(.2)
    return False
def probe(f):
    """Frame times, plus anything the decoder complains about."""
    r=subprocess.run(["ffprobe","-v","error","-select_streams","v","-show_entries","packet=dts_time","-of","csv=p=0",f],capture_output=True,text=True)
    d=[float(x.strip(",")) for x in r.stdout.split() if x.strip(",") not in("","N/A")]
    return d,max([b-a for a,b in zip(d,d[1:])] or [0]),min([b-a for a,b in zip(d,d[1:])] or [0])
class Client(threading.Thread):
    """A .ts player that can pause."""
    def __init__(s,path):
        super().__init__(daemon=True);s.data=b"";s.paused=False;s.done=False
        s.s=socket.create_connection(("127.0.0.1",PB));s.s.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,65536)
        s.s.sendall(f"GET {path} HTTP/1.1\r\nHost: x\r\n\r\n".encode());s.start()
    def run(s):
        try:
            while not s.done:
                if s.paused:time.sleep(.1);continue
                b=s.s.recv(65536)
                if not b:break
                s.data+=b
        except OSError:pass
    def save(s,f):open(f,"wb").write(s.data.split(b"\r\n\r\n",1)[1]);return f
    def close(s):s.done=True;s.s.shutdown(2);s.s.close()
for n,src,snd in(("a","testsrc2",440),("b","smptebars",880)):
    sh("ffmpeg","-v","error","-y","-f","lavfi","-i",f"{src}=s=640x360:r=25,format=yuv420p","-f","lavfi","-i",f"sine={snd}","-t","300","-c:v","libx264","-preset","ultrafast","-g","50","-bf","2","-c:a","aac",*(["-output_ts_offset","5000"] if n=="b" else []),"-f","mpegts",f"{W}/{n}.ts")
sh("ffmpeg","-v","error","-y","-i",f"{W}/a.ts","-t","240","-c","copy","-f","segment","-segment_time","4","-segment_format","mpegts",f"{W}/hls%03d.ts")
L="-v error -y -f lavfi -i testsrc2=s=640x360:r=24 -f lavfi -i sine=440:r=48000 -f lavfi -i sine=880:r=48000 -map 0 -map 1".split()
sh("ffmpeg",*L,"-c:v","libx264","-preset","ultrafast","-g","48","-bf","3","-pix_fmt","yuv420p","-c:a","aac","-t","40",f"{W}/f1.mkv")
sh("ffmpeg","-v","error","-y","-i",f"{W}/f1.mkv","-c","copy",f"{W}/f2.mp4")
sh("ffmpeg",*L,"-map","2","-c:v","libx264","-preset","ultrafast","-g","48","-pix_fmt","yuv420p","-c:a:0","ac3","-c:a:1","eac3","-t","40",f"{W}/f3.mkv")
sh("ffmpeg",*L,"-c:v","libx264","-preset","veryfast","-x264-params","open-gop=1:keyint=48:b-pyramid=normal","-bf","4","-pix_fmt","yuv420p","-c:a","libmp3lame","-ar","44100","-t","40",f"{W}/f4.avi")
sh("ffmpeg",*L,"-c:v","mpeg4","-vtag","XVID","-bf","2","-c:a","libmp3lame","-t","20",f"{W}/f5.avi")
# Films without an index. f6 also hides its length, as if made while it aired: six minutes, keyframes ten seconds
# apart, and a middle with far more in it than the rest. f7 only lost its index. f8 was cut off half-way.
sh("ffmpeg","-v","error","-y","-f","lavfi","-i","testsrc2=s=320x180:r=24,format=yuv420p,noise=alls=40:allf=t:enable='between(t,120,210)'","-f","lavfi","-i","sine=440:r=48000","-t","360","-c:v","libx264","-preset","ultrafast","-g","250","-bf","3","-c:a","aac",f"{W}/long.mkv")
with open(f"{W}/f6.mkv","wb") as h:subprocess.run(["ffmpeg","-v","error","-i",f"{W}/long.mkv","-c","copy","-f","matroska","-"],stdout=h,check=True)
raw=open(f"{W}/f1.mkv","rb").read();open(f"{W}/f7.mkv","wb").write(raw.replace(b"\x1c\x53\xbb\x6b",b"\x1c\x53\xbb\x6c"));open(f"{W}/f8.mkv","wb").write(raw[:len(raw)//2])
def frames(f,*sel):
    """A fingerprint of every decoded frame and sample."""
    r=subprocess.run(["ffmpeg","-v","error","-i",f,"-map",*sel,"-f","framehash","-hash","md5","-"],capture_output=True,text=True)
    return [x.split(",")[-1].strip() for x in r.stdout.splitlines() if x and x[0]!="#"],r.stderr.strip()
open(f"{W}/fake.py","w").write(open(f"{HERE}/fake_provider.py").read())
procs=[subprocess.Popen([sys.executable,f"{W}/fake.py",str(p),"old"]) for p in(P1,P2)]
json.dump({"port":PB,"username":"home","password":"tv","country":"PT","buffer_dir":W,"buffer_minutes":1,"providers":[
 {"name":"One","url":"http://127.0.0.1:9","backup_urls":[f"127.0.0.1:{P1}/"],"username":"bob","password":"pw"},
 {"name":"Late","url":f"http://127.0.0.1:{P1}","username":"late","password":"pw"},
 {"name":"Down","url":"http://127.0.0.1:9","username":"x","password":"y"},
 {"name":"List","kind":"m3u","url":f"http://127.0.0.1:{P2}/list.m3u"}]},open(f"{W}/c.json","w"))
time.sleep(1);by=subprocess.Popen([BIN,f"{W}/c.json"],stderr=open(f"{W}/log","w"))
try:
    ok("starts even with a provider down",until(lambda:not socket.socket().connect_ex(("127.0.0.1",PB)),30))
    ch={c["name"]:c["stream_id"] for c in json.loads(get(f"{B}/player_api.php?{A}&action=get_live_streams")[1])}
    ok("copies merge into one channel",set(ch)=={"RTP 1","SIC","HLS One"},str(list(ch)))
    rtp,sic,web=ch["RTP 1"],ch["SIC"],ch["HLS One"]
    ok("a backup address takes over",rtp>0 and "Expired" not in open(f"{W}/log").read() and "expired" in open(f"{W}/log").read(),"and an expired account is named")
    ok("wrong password is refused",get(f"{B}/live/home/no/{rtp}.ts")[0]==403 and get(f"{B}/get.php?username=home&password=x")[0]==403 and get(f"{B}/live/x/y/{rtp}/1/0.ts")[0]==403)
    ok("odd paths are refused",all(get(B+p)[0]==404 for p in("/live/home/tv/abc.ts","/live/home/tv/1/1/..%2f..%2fc.json","/live/home/tv/../../c.json","/live/home/tv/1/1/c.json")))
    ok("unknown channel is 503",get(f"{B}/live/home/tv/5.ts")[0]==503)
    t=time.time();s,b=get(f"{B}/live/home/tv/{rtp}.m3u8");ok("a channel opens quickly",s==200 and b"#EXTINF" in b,f"{time.time()-t:.1f}s")
    c=Client(f"/live/home/tv/{rtp}.ts");time.sleep(9)
    ctl("kill","101");ok("switches when a stream is cut",until(lambda:rec(rtp)["switches"]==1),rec(rtp)["playing"])
    time.sleep(8);c.close();d,hi,lo=probe(c.save(f"{W}/cut.ts"))
    ok("picture carries on across the switch",len(d)>300 and hi<1 and lo>-0.001,f"{len(d)} frames, biggest gap {hi:.2f}s, smallest step {lo:.3f}s")
    ctl("revive","101");ctl("freeze","102");t=time.time()
    ok("switches when a stream freezes",until(lambda:"FHD" in rec(rtp)["playing"],45),f"{time.time()-t:.1f}s");ctl("revive","102")
    c=Client(f"/live/home/tv/{rtp}.ts");time.sleep(5);c.paused=True;time.sleep(20);n=len(c.data);c.paused=False;time.sleep(4);c.close()
    d,hi,lo=probe(c.save(f"{W}/pause.ts"));ok("live TV can be paused and resumed",hi<1 and lo>-0.001 and d[-1]-d[0]>20,f"{d[-1]-d[0]:.0f}s of unbroken video")
    c=Client(f"/live/home/tv/{rtp}.ts?ago=30");time.sleep(3);c.close();d,_,_=probe(c.save(f"{W}/ago.ts"));ok("rewinds 30 seconds",d[-1]-d[0]>=28,f"{d[-1]-d[0]:.0f}s arrived at once")
    s,b=get(f"{B}/live/home/tv/{rtp}.m3u8");subprocess.run(["ffmpeg","-v","error","-y","-live_start_index","0","-t","25","-i",f"{B}/live/home/tv/{rtp}.m3u8","-c","copy",f"{W}/hls.ts"],timeout=60)
    d,hi,_=probe(f"{W}/hls.ts");ok("HLS players can rewind through the buffer",d[-1]-d[0]>20 and hi<1,f"{d[-1]-d[0]:.0f}s, biggest gap {hi:.2f}s")
    r=rec(rtp);ok("buffer stays within its limit",until(lambda:rec(rtp)["buffered_seconds"]>=55,40) and (time.sleep(12) or rec(rtp)["buffered_seconds"]<=66),str(rec(rtp)["buffered_seconds"])+"s")
    files=[f for f in os.listdir(W+"/blood-iptv-buffer") if f.startswith(str(rtp))];ok("old pieces are deleted",len(files)<=40,f"{len(files)} files")
    t=time.time();c=Client(f"/live/home/tv/{sic}.ts");ok("zapping works on a one-connection account",until(lambda:len(c.data)>50000),f"{time.time()-t:.1f}s");ok("never more than one connection",ctl("stats")["peak"]==1,"peak "+str(ctl("stats")["peak"]))
    c.close();s,b=get(f"{B}/live/home/tv/{web}.m3u8");ok("HLS sources work",s==200 and b"#EXTINF" in b)
    ok("a channel's own headers are sent",ctl("stats",p=P2)["agents"]["live.m3u8"]=="Special/1")
    c=Client(f"/live/home/tv/{web}.ts");time.sleep(14);c.close();d,hi,lo=probe(c.save(f"{W}/web.ts"));ok("HLS sources play without gaps",len(d)>200 and hi<1 and lo>-0.001,f"{len(d)} frames, gap {hi:.2f}s")
    c=Client(f"/timeshift/home/tv/60/2026-12-29:20-00/{rtp}.ts");time.sleep(7);c.close();l=[x for x in ctl("stats")["log"] if "timeshift" in x]
    ok("catch-up reaches the provider in its own time zone",len(c.data)>50000 and l and "/60/2026-12-29:21-00/101.ts" in l[-2] and "timeshift.php" in l[-1] and "start=2026-12-29:21-00" in l[-1],"and falls back to the older address")
    ok("catch-up is refused where there is none",get(f"{B}/timeshift/home/tv/60/2026-12-29:20-00/{sic}.ts")[0]==404)
    ok("programme listings pass through",json.loads(get(f"{B}/player_api.php?{A}&action=get_short_epg&stream_id={rtp}")[1])["epg_listings"][0]["stream"]=="101" and b"Telejornal" in get(f"{B}/xmltv.php?{A}")[1])
    time.sleep(1);ok("connections are handed back",sum(ctl("stats")["open"].values())<=1,str(ctl("stats")["open"]))
    ctl("kill","101");ctl("kill","102");t=time.time();ok("says so when nothing works",get(f"{B}/live/home/tv/{rtp}.ts",60)[0]==503,f"{time.time()-t:.0f}s");ctl("revive","101");ctl("revive","102")
    ok("recovers afterwards",until(lambda:get(f"{B}/live/home/tv/{rtp}.m3u8",60)[0]==200,70))
    x=[socket.create_connection(("127.0.0.1",PB)) for _ in range(20)];ok("idle connections don't block others",get(f"{B}/")[0]==200);[y.close() for y in x]
    ok("still running",by.poll() is None)
    if os.path.exists(f"/proc/{by.pid}/status"):print("memory",re.search(r"VmRSS:\s+(.*)",open(f"/proc/{by.pid}/status").read())[1])
    # A playlist on its own, with a gzipped guide.
    json.dump({"port":PB+1,"username":"home","password":"tv","buffer_dir":W+"/two","providers":[{"kind":"m3u","url":f"http://127.0.0.1:{P2}/list.m3u"}]},open(f"{W}/d.json","w"));os.mkdir(W+"/two")
    two=subprocess.Popen([BIN,f"{W}/d.json"],stderr=subprocess.DEVNULL);procs.append(two)
    ok("a playlist's zipped guide is unpacked",until(lambda:not socket.socket().connect_ex(("127.0.0.1",PB+1))) and get(f"http://127.0.0.1:{PB+1}/xmltv.php?{A}")[1].count(b"From the guide")==80);two.kill()
    ok("passwords stay out of the log","pw" not in open(f"{W}/log").read())
    # Films
    api=lambda a:json.loads(get(f"{B}/player_api.php?{A}&action={a}")[1])
    ok("films and series are listed",[x["name"] for x in api("get_vod_streams")][:2]==["The MKV","The MP4"] and api("get_series")[0]["name"]=="A Series")
    F=f"{B}/movie/home/tv"
    t0=time.time();x=frames(f"{F}/501.mkv.m3u8","0:v");y=frames(f"{W}/f1.mkv","0:v")
    ok("an MKV plays with every frame intact",x[0]==y[0] and len(x[0])>900 and not x[1],f"{len(x[0])}/{len(y[0])} frames in {time.time()-t0:.0f}s {x[1][:200]}")
    x=frames(f"{F}/501.mkv.m3u8","0:a");y=frames(f"{W}/f1.mkv","0:a");n=min(len(x[0]),len(y[0]))
    ok("and its sound",n>1800 and abs(len(x[0])-len(y[0]))<=2 and len(set(x[0])&set(y[0]))>len(set(y[0]))*.95 and not x[1],f"{len(x[0])}/{len(y[0])} {x[1][:200]}")
    x=frames(f"{F}/503.mkv.m3u8","0:a");y=frames(f"{W}/f3.mkv","0:a:0")
    ok("Dolby sound too",len(y[0])>1000 and abs(len(x[0])-len(y[0]))<=2 and not x[1],f"{len(x[0])}/{len(y[0])} {x[1][:200]}")
    for part in("0:v","0:a"):
        x=frames(f"{F}/504.avi.m3u8",part);y=frames(f"{W}/f4.avi",part);ok("an AVI plays with every frame intact" if part=="0:v" else "and its MP3 sound",x[0]==y[0] and len(x[0])>900 and not x[1],f"{len(x[0])}/{len(y[0])} {x[1][:200]}")
    r=urllib.request.urlopen(f"{F}/504.avi.m3u8");u=r.url.rsplit("/",1)[0];open(f"{W}/late.ts","wb").write(get(f"{u}/3.ts")[1]);n=round(sum(float(x) for x in re.findall(r"EXTINF:([\d.]+)",r.read().decode())[:3])*24)
    # Pictures shown before the first whole one need the piece before, so a player leaves them out.
    x=frames(f"{W}/late.ts","0:v")[0];y=frames(f"{W}/f4.avi","0:v")[0];k=y.index(x[8])-8;ok("skipping ahead in an AVI lands on the right frames",len(x)>90 and 0<=k-n<=4 and x[8:]==y[k+8:k+len(x)],f"{len(x)} frames from {k}, expected {n}")
    ok("an Xvid film is refused, for the app to explain",get(f"{F}/505.avi.m3u8")[0]==503 and get(f"{F}/505.avi")[1]==open(f"{W}/f5.avi","rb").read())
    ok("a film's pieces are spelled out in full, for Windows",b"\n/film/home/tv/" in get(f"{F}/501.mkv.m3u8")[1])
    u=urllib.request.urlopen(f"{F}/501.mkv.m3u8").url.rsplit("/",1)[0];open(f"{W}/late.mp4","wb").write(get(f"{u}/init.mp4?a=0")[1]+get(f"{u}/4.m4s?a=0")[1])
    x=frames(f"{W}/late.mp4","0:v");y=frames(f"{W}/f1.mkv","0:v")[0];ok("skipping ahead lands on the right frames",len(x[0])>90 and x[0]==y[4*144:4*144+len(x[0])] and not x[1],f"{len(x[0])} frames {x[1][:200]}")
    # Films without an index
    def pieces(i):r=urllib.request.urlopen(f"{F}/{i}.mkv.m3u8");return r.url.rsplit("/",1)[0],re.findall(r"#EXTINF:([\d.]+)",r.read().decode())
    whole=frames(f"{W}/long.mkv","0:v")[0];ctl("freeze","slow");t0=time.time();u,q=pieces(506);first=time.time()-t0
    ok("a film without an index opens without a full download",first<6 and len(q)==30 and abs(sum(map(float,q))-360)<1,f"{first:.1f}s of about {os.path.getsize(f'{W}/f6.mkv')/3.2e6:.0f}s, {len(q)} pieces, {sum(map(float,q)):.1f}s long")
    head=get(f"{u}/init.mp4?a=0")[1]
    for k in(24,12,14,29,3):
        t0=time.time();b=get(f"{u}/{k}.m4s?a=0",60)[1];took=time.time()-t0;open(f"{W}/late.mp4","wb").write(head+b);x=frames(f"{W}/late.mp4","0:v");n=k*288//250*250
        ok(f"skipping to {k*12}s in it lands on the right frames",len(x[0])>30 and x[0]==whole[n:n+len(x[0])] and not x[1] and took<12,f"{len(x[0])} frames in {took:.1f}s {x[1][:200]}")
    ctl("revive","slow")
    for i,like in((506,"long"),(507,"f1"),(508,"f8")):
        x=frames(f"{F}/{i}.mkv.m3u8","0:v");y=frames(f"{W}/{like}.mkv","0:v");d=len(y[0])-len(x[0])
        ok(f"every frame of film {i} plays",0<=d<=(3 if i==508 else 0) and x[0][:-3]==y[0][:len(x[0])-3] and not x[1],f"{len(x[0])}/{len(y[0])} {x[1][:200]}")
        x=frames(f"{F}/{i}.mkv.m3u8","0:a");y=frames(f"{W}/{like}.mkv","0:a");ok("and its sound",len(x[0])>400 and abs(len(x[0])-len(y[0]))<=3 and not x[1],f"{len(x[0])}/{len(y[0])} {x[1][:200]}")
    # Windows asks for four pieces at once. They should come over one download.
    ctl("freeze","slow");before=ctl("stats")["films"];u=urllib.request.urlopen(f"{F}/501.mkv.m3u8").url.rsplit("/",1)[0];got=[];t0=time.time()
    q=[threading.Thread(target=lambda k=k:got.append(len(get(f"{u}/{k}.m4s?a=0",60)[1]))) for k in range(4)];[x.start() for x in q];[x.join() for x in q];ctl("revive","slow")
    ok("four pieces at once arrive over one download",len(got)==4 and min(got)>10000 and ctl("stats")["films"]-before<=4,f"{ctl('stats')['films']-before} downloads, {time.time()-t0:.1f}s")
    b=get(f"{F}/502.mp4")[1];ok("an MP4 arrives byte for byte",b==open(f"{W}/f2.mp4","rb").read(),f"{len(b)} bytes")
    q=urllib.request.Request(f"{F}/502.mp4",headers={"Range":"bytes=1000-1999"})
    with urllib.request.urlopen(q) as r:ok("and in parts",r.status==206 and r.read()==b[1000:2000] and r.headers["Content-Range"].startswith("bytes 1000-1999/"))
    c=Client(f"/live/home/tv/{sic}.ts");time.sleep(9);c.close();ok("a channel takes over from a film",len(c.data)>300000,f"{len(c.data)} bytes")
    ok("never more than one connection",ctl("stats")["peak"]<=1)
    # A recording, starting two minutes in the past and ending in twelve seconds, with a zap to another channel half-way.
    R=f"{W}/rec";os.mkdir(R);os.mkdir(W+"/three");n=int(time.time());C3=PB+2
    json.dump([{"id":1,"station":rtp,"channel":"RTP 1","title":"Show","start":n-120,"stop":n+18,"file":"show.ts"}],open(R+"/.blood-iptv.json","w"))
    json.dump({"port":C3,"username":"home","password":"tv","country":"PT","buffer_dir":W+"/three","recordings_dir":R,"providers":[{"url":f"http://127.0.0.1:{P1}","username":"bob","password":"pw"}]},open(f"{W}/e.json","w"))
    by.terminate();by.wait();by=subprocess.Popen([BIN,f"{W}/e.json"],stderr=open(f"{W}/log3","w"));T=f"http://127.0.0.1:{C3}"
    until(lambda:not socket.socket().connect_ex(("127.0.0.1",C3)));time.sleep(8)
    ok("a recording can be watched while it is made",(lambda r:r[0]==200 and b"EVENT" in r[1] and r[1].count(b"EXTINF")>1)(get(f"{T}/tape/home/tv/1/index.m3u8")))
    ok("and keeps the only connection",get(f"{T}/live/home/tv/{sic}.m3u8",40)[0]==503)
    ok("it ends by itself",until(lambda:b"ENDLIST" in get(f"{T}/tape/home/tv/1/index.m3u8")[1],20))
    d,hi,lo=probe(R+"/show.ts");ok("the file has every picture",d and d[-1]-d[0]>14 and hi<.05 and lo>=0,f"{d and d[-1]-d[0]:.0f}s, longest gap {hi:.2f}s")
    x=frames(f"{T}/tape/home/tv/1/index.m3u8","0:v");y=frames(R+"/show.ts","0:v");ok("the playlist shows the same",x[0]==y[0] and len(y[0])>350 and not x[1]+y[1],f"{len(x[0])}/{len(y[0])} {(x[1]+y[1])[:200]}")
    ok("the list is saved",json.load(open(R+"/.blood-iptv.json"))[0]["over"])
finally:
    for p in procs+[by]:p.kill()
print("log:",f"{W}/log");sys.exit(bool(fails))
