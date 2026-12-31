#!/usr/bin/env python3
"""Runs a real Blood IPTV against pretend providers. Usage: python3 tests/e2e.py path/to/blood-iptv
Needs ffmpeg, ffprobe and openssl."""
import json,os,re,socket,subprocess,sys,tempfile,time,urllib.request,urllib.error,threading
import xml.etree.ElementTree as ET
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
for n,sel in(("live",()),("picture",("-map","0:v")),("sound",("-map","0:a"))):
    sh("ffmpeg","-v","error","-y","-i",f"{W}/a.ts",*sel,"-t","240","-c","copy","-bsf:a","aac_adtstoasc","-f","hls","-hls_time","4","-hls_list_size","0","-hls_segment_type","fmp4","-hls_fmp4_init_filename",f"{n}_init.mp4","-hls_segment_filename",f"{W}/{n}_%03d.m4s",f"{W}/{n}.m3u8")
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
 {"name":"List","kind":"m3u","url":f"http://127.0.0.1:{P2}/list.m3u"},
 {"name":"Locks","kind":"m3u","url":f"http://127.0.0.1:{P2}/locked.m3u"}]},open(f"{W}/c.json","w"))
until(lambda:not any(socket.socket().connect_ex(("127.0.0.1",p)) for p in(P1,P2)));by=subprocess.Popen([BIN,f"{W}/c.json"],stderr=open(f"{W}/log","w"))
try:
    ok("starts even with a provider down",until(lambda:not socket.socket().connect_ex(("127.0.0.1",PB)),30))
    ch={c["name"]:c["stream_id"] for c in json.loads(get(f"{B}/player_api.php?{A}&action=get_live_streams")[1])}
    ok("copies merge into one channel",set(ch)=={"RTP 1","SIC","HLS One","Boxed One","Split One","Locked Box","Locked One","Sealed One"},str(list(ch)))
    rtp,sic,web=ch["RTP 1"],ch["SIC"],ch["HLS One"]
    ok("a backup address takes over",rtp>0 and "Expired" not in open(f"{W}/log").read() and "expired" in open(f"{W}/log").read(),"and an expired account is named")
    ok("wrong password is refused",get(f"{B}/live/home/no/{rtp}.ts")[0]==403 and get(f"{B}/get.php?username=home&password=x")[0]==403 and get(f"{B}/live/x/y/{rtp}/1/0.ts")[0]==403)
    ok("odd paths are refused",all(get(B+p)[0]==404 for p in("/live/home/tv/abc.ts","/live/home/tv/1/1/..%2f..%2fc.json","/live/home/tv/../../c.json","/live/home/tv/1/1/c.json")))
    def odd(b):
        with socket.create_connection(("127.0.0.1",PB)) as c:c.settimeout(5);c.sendall(b);return c.recv(99)
    ok("odd bytes in a request do no harm",all(b" 200 " in odd(b"GET / HTTP/1.1\r\n"+h+b"\r\n\r\n") for h in(b"User-Agent: Jos\xc3\xa9",b"abcd\xc3\xa9: 1",b"\xff\xfe\xff\xfe\xff\xfe")) and by.poll() is None)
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
    c=Client(f"/live/home/tv/{ch['Locked One']}.ts");time.sleep(22);c.close();d,hi,lo=probe(c.save(f"{W}/locked.ts"));k=ctl("stats",p=P2)["keys"];y=set(frames(f"{W}/a.ts","0:v")[0]);x=frames(f"{W}/locked.ts","0:v")
    ok("encrypted HLS plays across key changes",len(d)>500 and hi<1 and lo>-0.001 and len({a[0] for a in k})>2 and set(x[0])<=y and not x[1],f"{len(d)} frames, gap {hi:.2f}s, {len({a[0] for a in k})} keys {x[1][:200]}")
    ok("each key is fetched once, with the channel's own headers",len(k)==len({a[0] for a in k}) and all(a[1:]==["Special/1","http://ref/"] for a in k),str(k[:2]))
    ok("DRM is refused in plain words",get(f"{B}/live/home/tv/{ch['Sealed One']}.ts",60)[0]==503 and "a kind of encryption that isn't supported" in open(f"{W}/log").read())
    box,split=ch["Boxed One"],ch["Split One"];get(f"{B}/live/home/tv/{box}.m3u8");orig={k:set(frames(f"{W}/a.ts",k)[0]) for k in("0:v","0:a")}
    ok("fragmented MP4 is the first choice",get(f"{B}/live/home/tv/{box}.m3u8")[0]==200 and "FHD" in rec(box)["playing"],rec(box)["playing"])
    c=Client(f"/live/home/tv/{box}.ts");time.sleep(6);c.paused=True;time.sleep(8);c.paused=False;time.sleep(3);c.close();d,hi,lo=probe(c.save(f"{W}/box.ts"))
    ok("fragmented MP4 plays, and can be paused",len(d)>250 and hi<.05 and lo>0,f"{len(d)} frames, gap {hi:.2f}s, smallest step {lo:.3f}s")
    def same(f):
        """Whether every picture and sound is one the provider sent. The cut-off end doesn't count."""
        out=[]
        for k in("0:v","0:a"):
            x,e=frames(f,k);out.append((len(x),len([y for y in x[2:-2] if y not in orig[k]])))
        s=[float(subprocess.run(["ffprobe","-v","error","-select_streams",k,"-show_entries","stream=start_time","-of","csv=p=0",f],capture_output=True,text=True).stdout.split()[0].strip(",") or 0) for k in "va"]
        return abs(s[0]-s[1])<.3 and out[0][0]>200 and out[0][1]==0 and out[1][0]>300 and out[1][1]<=2,f"{out} (count, wrong) for picture and sound, which start {abs(s[0]-s[1]):.2f}s apart"
    ok("and not a frame is changed",*same(f"{W}/box.ts"))
    c=Client(f"/live/home/tv/{box}.ts?ago=15");time.sleep(2);c.close();d,_,_=probe(c.save(f"{W}/boxago.ts"));ok("and rewound",d[-1]-d[0]>=13,f"{d[-1]-d[0]:.0f}s arrived at once")
    c=Client(f"/live/home/tv/{box}.ts");time.sleep(4);ctl("kill","mp4",P2);x=until(lambda:"FHD" not in rec(box)["playing"]);time.sleep(6);c.close();ctl("revive","mp4",P2);d,hi,lo=probe(c.save(f"{W}/boxcut.ts"))
    ok("switching from fragmented MP4 to MPEG-TS carries on",x and len(d)>300 and hi<1 and lo>-0.001,f"{len(d)} frames, gap {hi:.2f}s, smallest step {lo:.3f}s")
    get(f"{B}/live/home/tv/{split}.m3u8",40);c=Client(f"/live/home/tv/{split}.ts");time.sleep(16);c.close();c.save(f"{W}/split.ts");ok("sound sent apart is joined to its picture",*same(f"{W}/split.ts"))
    get(f"{B}/live/home/tv/{ch['Locked Box']}.m3u8",40);c=Client(f"/live/home/tv/{ch['Locked Box']}.ts");time.sleep(16);c.close();c.save(f"{W}/shut.ts");ok("encrypted fragmented MP4 plays too",*same(f"{W}/shut.ts"))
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
    # Two Xtream providers that use the same guide id for different channels, and a playlist.
    P3,PG=19003,PB+3;procs.append(subprocess.Popen([sys.executable,f"{W}/fake.py",str(P3),"other"]));os.mkdir(W+"/four")
    json.dump({"port":PG,"username":"home","password":"tv","country":"PT","buffer_dir":W+"/four","providers":[{"url":f"http://127.0.0.1:{P1}","username":"bob","password":"pw"},{"url":f"http://127.0.0.1:{P3}","username":"bob","password":"pw"},{"kind":"m3u","url":f"http://127.0.0.1:{P2}/list.m3u"}]},open(f"{W}/g.json","w"))
    until(lambda:not socket.socket().connect_ex(("127.0.0.1",P3)));four=subprocess.Popen([BIN,f"{W}/g.json"],stderr=open(f"{W}/log4","w"));procs.append(four);until(lambda:not socket.socket().connect_ex(("127.0.0.1",PG)))
    G=f"http://127.0.0.1:{PG}";gid={c["name"]:c["epg_channel_id"] for c in json.loads(get(f"{G}/player_api.php?{A}&action=get_live_streams")[1])}
    def guide():
        """Each channel's titles, from a guide that has to be valid XML."""
        t=ET.fromstring(get(f"{G}/xmltv.php?{A}")[1]);tags=[x.tag for x in t]
        assert tags==sorted(tags) and sorted(x.get("id") for x in t.iter("channel"))==sorted(gid.values())
        return {n:[p.find("title").text for p in t.iter("programme") if p.get("channel")==i] for n,i in gid.items()}
    g=guide();ok("one guide covers every provider",{"RTP 1","SIC","TVI","HLS One"}<=set(g) and [len(g[n]) for n in("RTP 1","SIC","TVI","HLS One")]==[40,40,40,80],str({n:len(x) for n,x in g.items()}))
    ok("a shared guide id doesn't mix programmes up","Telejornal" in g["RTP 1"] and "Other & Telejornal" in g["TVI"] and not any("Other" in x for x in g["RTP 1"]+g["SIC"]) and all("Other" in x for x in g["TVI"]))
    ok("the playlist names the same ids",set(re.findall('tvg-id="(.*?)"',get(f"{G}/get.php?{A}")[1].decode()))==set(gid.values()))
    ctl("kill","guide");g=guide();ok("a guide that fails doesn't lose the others",not g["RTP 1"] and len(g["TVI"])==40 and len(g["HLS One"])==80 and "Other & Telejornal" in g["SIC"],"and another provider's stands in");ctl("revive","guide")
    ctl("freeze","guide");g=guide();ok("nor does one that is cut short",len(g["RTP 1"])==40 and len(g["TVI"])==40 and len(g["HLS One"])==80);ctl("revive","guide")
    four.kill();ok("a failed guide is named without its login","guide at 127.0.0.1" in open(f"{W}/log4").read() and "pw" not in open(f"{W}/log4").read())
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
    whole=frames(f"{W}/long.mkv","0:v")[0];size=os.path.getsize(f"{W}/f6.mkv");ctl("freeze","slow")
    # Counted in bytes and connections, since the pretend provider is not equally fast everywhere.
    def cost(f):a=ctl("stats");t0=time.time();r=f();b=ctl("stats");return r,(b["film_bytes"]-a["film_bytes"])/size,b["films"]-a["films"],time.time()-t0
    (u,q),part,n,took=cost(lambda:pieces(506))
    ok("a film without an index opens without a full download",part<.2 and len(q)==30 and abs(sum(map(float,q))-360)<1,f"{part:.0%} of it in {took:.1f}s, {len(q)} pieces, {sum(map(float,q)):.1f}s long")
    head=get(f"{u}/init.mp4?a=0")[1]
    for k in(24,12,14,29,3):
        b,part,tries,took=cost(lambda:get(f"{u}/{k}.m4s?a=0",60)[1]);open(f"{W}/late.mp4","wb").write(head+b);x=frames(f"{W}/late.mp4","0:v");n=k*288//250*250
        ok(f"skipping to {k*12}s in it lands on the right frames",len(x[0])>30 and x[0]==whole[n:n+len(x[0])] and not x[1] and part<.35 and tries<=5,f"{len(x[0])} frames for {part:.0%} of the film, {tries} connections, {took:.1f}s {x[1][:200]}")
    ctl("revive","slow")
    for i,like in((506,"long"),(507,"f1"),(508,"f8")):
        x=frames(f"{F}/{i}.mkv.m3u8","0:v");y=frames(f"{W}/{like}.mkv","0:v");d=len(y[0])-len(x[0])
        ok(f"every frame of film {i} plays",0<=d<=(3 if i==508 else 0) and x[0][:-3]==y[0][:len(x[0])-3] and not x[1],f"{len(x[0])}/{len(y[0])} {x[1][:200]}")
        x=frames(f"{F}/{i}.mkv.m3u8","0:a");y=frames(f"{W}/{like}.mkv","0:a");ok("and its sound",len(x[0])>400 and abs(len(x[0])-len(y[0]))<=3 and not x[1],f"{len(x[0])}/{len(y[0])} {x[1][:200]}")
    # Windows asks for four pieces at once. They should come over one download, the first
    # piece first even when it is asked for last.
    ctl("freeze","slow");before=ctl("stats")["films"];u=urllib.request.urlopen(f"{F}/501.mkv.m3u8").url.rsplit("/",1)[0];got=[];t0=time.time()
    q=[threading.Thread(target=lambda k=k:got.append((len(get(f"{u}/{k}.m4s?a=0",60)[1]),k))) for k in (3,1,2,0)];[(x.start(),time.sleep(.05)) for x in q];[x.join() for x in q];ctl("revive","slow")
    ok("four pieces at once arrive over one download",len(got)==4 and min(got)[0]>10000 and got[0][1]==0 and ctl("stats")["films"]-before<=4,f"{ctl('stats')['films']-before} downloads, {time.time()-t0:.1f}s, in order {[k for _,k in got]}")
    b=get(f"{F}/502.mp4")[1];ok("an MP4 arrives byte for byte",b==open(f"{W}/f2.mp4","rb").read(),f"{len(b)} bytes")
    q=urllib.request.Request(f"{F}/502.mp4",headers={"Range":"bytes=1000-1999"})
    with urllib.request.urlopen(q) as r:ok("and in parts",r.status==206 and r.read()==b[1000:2000] and r.headers["Content-Range"].startswith("bytes 1000-1999/"))
    c=Client(f"/live/home/tv/{sic}.ts");time.sleep(9);c.close();ok("a channel takes over from a film",len(c.data)>300000,f"{len(c.data)} bytes")
    ok("never more than one connection",ctl("stats")["peak"]<=1)
    # The same over https, which goes through curl.
    running=lambda:[l for l in subprocess.run(["ps","-axww","-o","args"],capture_output=True,text=True).stdout.splitlines() if re.match(r"(\S*/)?curl .*--speed-limit",l)]
    P4=19004;C4=PB+4;sh("openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","2","-subj","/CN=localhost","-addext","subjectAltName=IP:127.0.0.1","-keyout",f"{W}/key.pem","-out",f"{W}/cert.pem","-batch")
    procs.append(subprocess.Popen([sys.executable,f"{W}/fake.py",str(P4),"tls"]));os.mkdir(W+"/five")
    json.dump({"port":C4,"username":"home","password":"tv","country":"PT","buffer_dir":W+"/five","providers":[{"url":f"https://127.0.0.1:{P4}","username":"bob","password":"pw"}]},open(f"{W}/f.json","w"))
    # The server stops when no provider answers at its start, and a busy machine needs a while to start the pretend one.
    ok("the pretend https provider is up",until(lambda:not socket.socket().connect_ex(("127.0.0.1",P4))))
    def secure(**env):
        p=subprocess.Popen([BIN,f"{W}/f.json"],stderr=open(f"{W}/log4","w"),env={**os.environ,**env});procs.append(p);return p
    names=lambda:[c["name"] for c in json.loads(get(f"http://127.0.0.1:{C4}/player_api.php?{A}&action=get_live_streams")[1])]
    p=secure();ok("an unknown certificate is refused",until(lambda:"the secure connection ended" in open(f"{W}/log4").read()) and socket.socket().connect_ex(("127.0.0.1",C4))!=0);p.kill();p.wait()
    p=secure(CURL_CA_BUNDLE=f"{W}/cert.pem");ok("https providers load",until(lambda:not socket.socket().connect_ex(("127.0.0.1",C4))) and "SIC" in names())
    i={c["name"]:c["stream_id"] for c in json.loads(get(f"http://127.0.0.1:{C4}/player_api.php?{A}&action=get_live_streams")[1])}["RTP 1"]
    PB,keep=C4,PB;c=Client(f"/live/home/tv/{i}.ts");PB=keep;until(lambda:len(c.data)>300000)
    curls=running()
    ok("https channels play",len(c.data)>300000,f"{len(c.data)} bytes");ok("curl runs with fixed arguments",len(curls)==1 and not any(x in curls[0] for x in("127.0.0.1","bob")),str(curls)[:300]);c.close()
    b=get(f"http://127.0.0.1:{C4}/movie/home/tv/502.mp4",60)[1];ok("https films arrive byte for byte",b==open(f"{W}/f2.mp4","rb").read(),f"{len(b)} bytes")
    q=urllib.request.Request(f"http://127.0.0.1:{C4}/movie/home/tv/502.mp4",headers={"Range":"bytes=1000-1999"})
    with urllib.request.urlopen(q) as r:ok("and in parts",r.status==206 and r.read()==b[1000:2000])
    p.kill()
    ok("no curl is left behind",until(lambda:not running(),15))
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
    if by.poll() is not None:print("THE SERVER STOPPED:",by.poll(),open(f"{W}/log").read()[-3000:])
    for p in procs+[by]:p.kill()
print("log:",f"{W}/log");sys.exit(bool(fails))
