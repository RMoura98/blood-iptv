"""Opens the real app against a pretend provider, uses it, and photographs it. Linux only; needs ffmpeg, xdotool,
ImageMagick and an X display, such as from xvfb-run. Sound is checked too when PulseAudio runs.
Usage: python3 tests/linux_app.py path/to/blood-iptv-app shots"""
import json,os,re,shutil,subprocess as S,sys,tempfile,time,urllib.request
exe,shots=map(os.path.abspath,sys.argv[1:3]);here=os.path.dirname(os.path.abspath(__file__));w=os.environ.get("CLIPS") or tempfile.mkdtemp();os.makedirs(shots,exist_ok=True);bad=[]
def ff(*a):return S.Popen(["ffmpeg","-v","error","-y",*a])
def film(*a):return ff("-f","lavfi","-i","testsrc2=s=1280x720:r=24,format=yuv420p","-f","lavfi","-i","sine=440:r=48000","-t","300","-c:v","libx264","-preset","ultrafast","-g","48","-bf","3",*a)
if not os.path.exists(w+"/i25.ts"):
    jobs=[ff("-f","lavfi","-i",src+"=s=1280x720:r=25,format=yuv420p","-f","lavfi","-i",f"sine={hz}","-t","300","-c:v","libx264","-preset","ultrafast","-g","50","-c:a","aac",*(["-output_ts_offset","5000"] if n=="b" else []),"-f","mpegts",f"{w}/{n}.ts") for n,src,hz in(("a","testsrc2",440),("b","smptebars",880))]
    jobs+=[film("-c:a","aac",w+"/f1.mkv"),film("-c:a","ac3",w+"/f3.mkv"),film("-c:a","aac",w+"/f2.mp4")]
    assert not any(j.wait() for j in jobs)
    jobs=[ff("-f","lavfi","-i",f,"-f","lavfi","-i","sine","-t","60","-c:v","libx264","-preset","superfast","-b:v","6M","-g","100","-bf","2",*x,"-c:a","aac","-f","mpegts",f"{w}/{n}.ts") for n,f,x in(("p50","testsrc2=s=1280x720:r=50,format=yuv420p",[]),("i25","testsrc2=s=1920x1080:r=50,format=yuv420p,tinterlace=interleave_top",["-flags","+ilme+ildct","-x264-params","tff=1"]))]
    assert not any(j.wait() for j in jobs)
shutil.copy(here+"/fake_provider.py",w)
home=tempfile.mkdtemp();env=dict(os.environ,BLOOD_IPTV_HOME=home+"/app",HOME=home);os.makedirs(home+"/app");env.setdefault("XDG_RUNTIME_DIR",home)
def provider(port,*more):p=S.Popen([sys.executable,w+"/fake_provider.py",str(port),*more],stdout=S.DEVNULL,stderr=S.DEVNULL);time.sleep(1);return p
def login(**p):json.dump({"port":8080,"username":"x","password":"y","country":"PT","buffer_dir":".","providers":[dict(name="T",**p)]},open(home+"/app/settings.json","w"))
def ctl(p):urllib.request.urlopen("http://127.0.0.1:19001/ctl/"+p).read()
def start(log,**more):return S.Popen([exe],env=dict(env,**more),stderr=S.STDOUT,stdout=open(f"{shots}/{log}.log","w"))
def said(log):return open(f"{shots}/{log}.log",errors="replace").read()
def x(*a):return S.run(["xdotool",*map(str,a)],stdout=S.PIPE,text=True).stdout.strip()
def window():
    # By process: the title changes with what is on.
    for _ in range(60):
        h=x("search","--onlyvisible","--pid",a.pid)
        if h:
            h=h.split()[0];x("windowsize",h,1000,650);x("windowmove",h,0,0);x("windowfocus",h);return h
        time.sleep(.2)
    sys.exit("no window")
def shot(n):S.run(["import","-window","root",f"{shots}/{n}.png"])
def key(k):x("key",k);time.sleep(.1)
def click(a,b):x("mousemove",a,b);time.sleep(.6);x("click",1);time.sleep(.1)
def picture():return S.run(["import","-window","root","-crop","560x380+390+110","rgb:-"],stdout=S.PIPE).stdout
def moving(secs=1.5):a=picture();time.sleep(secs);return a!=picture()
def check(what,good):
    print("ok  " if good else "FAIL",what,flush=True)
    if not good:bad.append(what)
def until(f,secs):
    end=time.time()+secs
    while time.time()<end:
        if f():return True
        time.sleep(.3)
    return False
def shown(name,n=1,secs=15):return until(lambda:said("play").count(name+": picture after")>=n,secs)
def loud():
    try:raw=S.run("timeout 1 parec -d @DEFAULT_MONITOR@ --format=s16le --channels=1",shell=True,stdout=S.PIPE,stderr=S.DEVNULL).stdout
    except OSError:return None
    v=memoryview(raw[:len(raw)//2*2]).cast("h");return max(map(abs,v[len(v)//2:]),default=0) if len(v) else None
def drag(a,b,y=581):
    x("mousemove",a,y);time.sleep(.7);x("mousedown",1)
    for k in range(31):x("mousemove",a+(b-a)*k//30,y);time.sleep(.02)
    x("mouseup",1)
a=start("setup");window();time.sleep(2);shot("1-setup");check("the login form opens",a.poll() is None);a.kill();a.wait()
fake=provider(19001);login(kind="xtream",url="http://127.0.0.1:19001",username="bob",password="pw",max_connections=1)
a=start("play",BLOOD_IPTV_AUTOPLAY="1");h=window();check("a channel starts",shown("RTP 1"));time.sleep(5);shot("2-playing");check("it moves",moving())
sound=loud()
if sound is not None:
    check(f"there is sound ({sound})",sound>300);key("m");time.sleep(.6);check("mute",(loud() or 0)<30);key("m");time.sleep(.6);check("sound again",(loud() or 0)>300)
ctl("kill/101");check("another copy takes over",until(lambda:"playing PT: RTP1 HD" in said("play"),20));time.sleep(6);shot("4-switched")
before=picture();key("space");time.sleep(1);check("pause",not moving(3));shot("5-paused")
key("space");time.sleep(1);key("Left");key("Left");time.sleep(2);shot("6-behind");ctl("revive/101")
key("Down");check("the next channel",shown("SIC"));time.sleep(2);shot("7-next-channel");check("it moves",moving())
key("f");time.sleep(5);shot("8-full-screen");key("Escape");time.sleep(1);x("windowsize",h,1000,650);x("windowmove",h,0,0)
key("Up");check("back to the first channel",shown("RTP 1",2));time.sleep(12)
for p,q in((965,640),(655,800),(800,590)):drag(p,q);time.sleep(2);check(f"moves after dragging the bar from {p} to {q}",moving());shot(f"9-dragged-{q}")
for y in(447,481,413):click(915,613);time.sleep(.6);shot(f"9-menu-{y}");click(780,y);check(f"moves after another quality while behind ({y})",until(moving,12));shot(f"9-quality-{y}")
key("l");check("moves after LIVE",until(moving,8))
key("g");time.sleep(1);shot("20-guide");n=said("play").count("RTP 1: picture");click(230,131);check("a programme from its start",shown("RTP 1",n+1));time.sleep(2);shot("21-from-start");check("it moves",moving())
key("Right");time.sleep(1.5);check("moves after a skip",moving())
key("g");time.sleep(.5);click(32,116);time.sleep(2);click(200,110);check("an MKV film",shown("The MKV"));time.sleep(1);shot("23-film");check("it moves",moving())
# A skip past what has arrived opens a new connection, which the provider first refuses for a moment.
click(650,581);time.sleep(1);check("moves after a skip",until(moving,8));shot("24-film-skipped");key("space");time.sleep(.7);check("pause",not moving());key("space")
click(32,160);time.sleep(1.5);click(200,110);time.sleep(1.5);shot("25-episodes");click(200,150);check("an MP4 episode",shown("A Series · S1 E2 · Second"))
click(32,116);time.sleep(1);click(200,190);check("a film with Dolby sound",shown("Dolby"))
click(32,72);time.sleep(1);n=said("play").count("SIC: picture");click(200,162);check("live TV again",shown("SIC",n+1))
key("r");time.sleep(8);shot("40-recording");key("r");time.sleep(1.5);click(32,204);time.sleep(1);shot("41-recordings")
n=said("play").count(": picture after");click(200,70);check("watching a recording",until(lambda:said("play").count(": picture after")>n,10));time.sleep(1);shot("42-watching-it");check("it moves",moving(1));check("the recording is under Videos",any(f.endswith(".ts") for f in os.listdir(home+"/Videos/Blood IPTV")))
check("still running",a.poll() is None);x("windowclose",h);a.kill();a.wait();fake.kill()
smooth=provider(19002,"smooth");login(kind="xtream",url="http://127.0.0.1:19002",username="bob",password="pw")
a=start("smooth",BLOOD_IPTV_AUTOPLAY="1");window();time.sleep(13);key("i");time.sleep(1.5);shot("50-fifty");key("Down");time.sleep(22);shot("51-interlaced");a.kill();smooth.kill()
for l in said("smooth").splitlines():
    if "pictures a second" in l:print("    ",l)
for l in("play","smooth","setup"):print(f"--- {l}\n"+"\n".join(m for m in said(l).splitlines() if not re.match(r"ALSA|\[[WE]\]",m)))
print("failed:",bad or "nothing");sys.exit(bool(bad))
