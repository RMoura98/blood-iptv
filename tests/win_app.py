"""Opens the real app against a pretend provider and photographs it. Windows only; needs ffmpeg and Pillow.
Usage: python tests/win_app.py "Blood IPTV.exe" shots"""
import ctypes as C,json,os,re,shutil,subprocess as S,sys,tempfile,time,urllib.request
from ctypes import wintypes as T
from PIL import ImageGrab
u=C.windll.user32;u.SetProcessDPIAware()
exe,shots=map(os.path.abspath,sys.argv[1:3]);here=os.path.dirname(os.path.abspath(__file__));w=tempfile.mkdtemp();os.makedirs(shots,exist_ok=True)
def ff(*a):S.run(["ffmpeg","-v","error","-y",*a],check=True)
# Both move, since the test tells by that whether they play. The second one has its colours turned round.
for n,look,hz in(("a","",440),("b","negate,",880)):
    ff("-f","lavfi","-i",f"testsrc2=s=1280x720:r=25,{look}format=yuv420p","-f","lavfi","-i",f"sine={hz}","-t","300","-c:v","libx264","-preset","ultrafast","-g","50","-c:a","aac",*(["-output_ts_offset","5000"] if n=="b" else []),"-f","mpegts",f"{w}/{n}.ts")
def film(*a):ff("-f","lavfi","-i","testsrc2=s=1280x720:r=24,format=yuv420p","-f","lavfi","-i","sine=440:r=48000","-t","600","-c:v","libx264","-preset","ultrafast","-g","48","-bf","3",*a)
film("-c:a","aac",f"{w}/f1.mkv");film("-c:a","ac3",f"{w}/f3.mkv");ff("-i",f"{w}/f1.mkv","-c","copy",f"{w}/f2.mp4")
film("-c:a","libmp3lame",f"{w}/f4.avi");ff("-i",f"{w}/f4.avi","-t","60","-c:v","mpeg4","-vtag","XVID","-bf","2","-c:a","copy",f"{w}/f5.avi")
film("-g","250","-c:a","aac",f"{w}/g.mkv")
with open(f"{w}/f6.mkv","wb") as o:S.run(["ffmpeg","-v","error","-i",f"{w}/g.mkv","-c","copy","-f","matroska","-"],stdout=o,check=True)
shutil.copy(here+"/fake_provider.py",w)
fake=S.Popen([sys.executable,w+"/fake_provider.py","19001"],stdout=S.DEVNULL,stderr=S.DEVNULL);time.sleep(2)
home=w+"/home";os.makedirs(home);env=dict(os.environ,BLOOD_IPTV_HOME=home)
def ctl(p):urllib.request.urlopen("http://127.0.0.1:19001/ctl/"+p).read()
def shot(n):
    try:ImageGrab.grab().save(f"{shots}/{n}.png")
    except OSError as e:print("no screenshot",n,e)
def window(pid):
    out=[]
    @C.WINFUNCTYPE(T.BOOL,T.HWND,T.LPARAM)
    def f(h,_):
        p=T.DWORD();u.GetWindowThreadProcessId(h,C.byref(p))
        if p.value==pid and u.IsWindowVisible(h):out.append(h)
        return True
    u.EnumWindows(f,0);return out[0] if out else 0
def front(h):
    # Windows lets a program take the front only after some input, so tap Alt first.
    u.keybd_event(0x12,0,0,0);u.keybd_event(0x12,0,2,0);u.SetForegroundWindow(h);time.sleep(.3)
def key(vk):
    u.keybd_event(vk,0,0,0);time.sleep(.05);u.keybd_event(vk,0,2,0);time.sleep(.1)
def at(x,y):
    p=T.POINT(x,y);u.ClientToScreen(h,C.byref(p));u.SetCursorPos(p.x,p.y)
def click(x,y):
    p=T.POINT(x,y);u.ClientToScreen(h,C.byref(p));u.SetCursorPos(p.x,p.y);time.sleep(.6);u.mouse_event(2,0,0,0,0);time.sleep(.1);u.mouse_event(4,0,0,0,0);time.sleep(.1)
log=open(shots+"/setup.log","w");a=S.Popen([exe],env=env,stderr=log,stdout=log);time.sleep(8);shot("1-setup");print("setup running:",a.poll() is None,"window",window(a.pid));a.kill();a.wait()
json.dump({"port":8080,"username":"x","password":"y","country":"PT","buffer_dir":".","providers":[{"name":"T","kind":"xtream","url":"http://127.0.0.1:19001","username":"bob","password":"pw","max_connections":1}]},open(home+"/settings.json","w"))
log=open(shots+"/play.log","w");a=S.Popen([exe],env=dict(env,BLOOD_IPTV_AUTOPLAY="1"),stderr=log,stdout=log)
for _ in range(40):
    time.sleep(.25);h=window(a.pid)
    if h:break
r=T.RECT(0,0,1000,650);u.AdjustWindowRect(C.byref(r),0xCF0000,0);u.SetWindowPos(h,0,0,0,r.right-r.left,r.bottom-r.top,0x4);front(h)
time.sleep(1);shot("1-drop");time.sleep(11);shot("2-playing")
ctl("kill/101");time.sleep(5);shot("3-switching");time.sleep(14);shot("4-switched")
key(0x20);time.sleep(7);shot("5-paused")
key(0x20);key(0x25);key(0x25);time.sleep(4);shot("6-behind")
key(0x28);time.sleep(12);shot("7-next-channel")
key(0x46);time.sleep(5);at(500,300);time.sleep(.2);at(520,300);time.sleep(.5);shot("8-full-screen");key(0x1B);time.sleep(3)
ctl("revive/101");key(0x26);time.sleep(12);shot("9-back")
# Drag the play bar back the way a hand does. The picture has to keep moving afterwards.
def moving():
    q=ImageGrab.grab((400,140,980,520)).tobytes();time.sleep(2);return ImageGrab.grab((400,140,980,520)).tobytes()!=q
def drag(a,b,y=581):
    at(a-3,y);time.sleep(.2);at(a,y);time.sleep(.6);u.mouse_event(2,0,0,0,0)
    for k in range(41):at(a+(b-a)*k//40,y);time.sleep(.03)
    u.mouse_event(4,0,0,0,0)
time.sleep(20);dragged=[]
for fr,to in((965,640),(655,800),(800,590)):drag(fr,to);time.sleep(6);dragged.append(moving());shot(f"9-dragged-{len(dragged)}")
behind=[int(l.split(" s behind")[0].split()[-1]) for l in open(shots+"/play.log",encoding="utf-8",errors="replace") if "s behind" in l][-3:]
print("moving after each drag:",dragged,"seconds behind:",behind);dragged.append(max(behind+[0])>=12)
# Another quality while well behind live: Full HD, then Auto again.
changed=[]
for y in(447,481,413):click(915,613);time.sleep(.6);shot(f"9-menu-{y}");click(780,y);time.sleep(9);changed.append(moving());shot(f"9-quality-{y}")
print("moving after each change of quality while behind:",changed);dragged+=changed
key(0x47);time.sleep(2);shot("20-guide");click(230,131);time.sleep(9);shot("21-from-start")
key(0x47);time.sleep(1);click(32,116);time.sleep(3);shot("22-movies");click(200,110);time.sleep(8);shot("23-film")
click(650,581);time.sleep(6);shot("24-film-skipped")
click(32,160);time.sleep(3);click(200,110);time.sleep(3);shot("25-episodes");click(200,150);time.sleep(6);shot("26-episode-mp4")
click(32,116);time.sleep(1);click(200,190);time.sleep(8);shot("27-dolby")
click(200,230);time.sleep(8);shot("29-avi");click(650,581);time.sleep(6);shot("30-avi-skipped");click(200,270);time.sleep(8);shot("31-xvid")
# A film without an index has to play, and carry on after a skip.
click(200,325);time.sleep(8);shot("32-no-index");loose=[moving()];click(650,581);time.sleep(8);shot("32-no-index-skipped");loose.append(moving());shot("32-no-index-later");print("no index, moving at first and after a skip:",loose)
click(32,72);time.sleep(1);click(200,162);time.sleep(8);shot("28-tv-again")
# Record what is on, stop, and watch it.
key(0x52);time.sleep(9);shot("40-recording");key(0x52);time.sleep(2);click(32,204);time.sleep(2);shot("41-recordings");click(200,70);time.sleep(7);shot("42-watching-it")
# The small window: its size, above another window, moved by its picture, resized by its edge, and back.
def rect():
    r=T.RECT();u.GetWindowRect(h,C.byref(r));return r.left,r.top,r.right,r.bottom
def above():return bool(u.GetWindowLongW(h,-20)&8)
def pull(x,y,dx,dy):
    u.SetCursorPos(x-3,y);time.sleep(.2);u.SetCursorPos(x,y);time.sleep(.4);u.mouse_event(2,0,0,0,0);time.sleep(.1)
    for k in range(21):u.SetCursorPos(x+dx*k//20,y+dy*k//20);time.sleep(.03)
    time.sleep(.2);u.mouse_event(4,0,0,0,0);time.sleep(.6)
def near(p,q,by=6):return all(abs(m-n)<=by for m,n in zip(p,q))
click(32,72);time.sleep(1);click(200,162);time.sleep(8);small={};usual=rect();front(h);key(0x50);time.sleep(2);p=rect();k=u.GetDpiForWindow(h)/96
small["size"]=near((p[2]-p[0],p[3]-p[1]),(426*k,240*k));small["above"]=above()
pad=S.Popen(["notepad.exe"]);time.sleep(4);pw=window(pad.pid) or u.GetForegroundWindow();u.ShowWindow(pw,3);front(pw);time.sleep(1.5);shot("70-small-over-notepad")
u.WindowFromPoint.argtypes=[T.POINT];u.WindowFromPoint.restype=T.HWND;u.GetAncestor.restype=T.HWND
small["in front of notepad"]=u.GetAncestor(u.WindowFromPoint(T.POINT((p[0]+p[2])//2,(p[1]+p[3])//2)),2)==h
q=ImageGrab.grab(p).tobytes();time.sleep(1.5);small["runs"]=q!=ImageGrab.grab(p).tobytes()
pull((p[0]+p[2])//2,(p[1]+p[3])//2-20,-200,-120);r=rect();small["moved"]=near(r,(p[0]-200,p[1]-120,p[2]-200,p[3]-120));shot("71-small-moved")
pull(r[0]+2,(r[1]+r[3])//2,-160,0);z=rect();wide,high=z[2]-z[0],z[3]-z[1];small["resized"]=wide>r[2]-r[0]+120 and abs(wide*9/16-high)<=8;shot("72-small-resized")
front(h);key(0x50);time.sleep(2);small["back"]=near(rect(),usual) and not above();shot("73-back")
key(0x46);time.sleep(3);key(0x50);time.sleep(3);small["from full screen"]=near(rect(),z);key(0x1B);time.sleep(2);small["back again"]=near(rect(),usual);pad.kill()
print("small window:",small,"first",p,"moved",r,"resized",z,"usual",usual,"now",rect())
alive=a.poll() is None
u.PostMessageW(h,0x10,0,0)
try:print("closed by its own button:",a.wait(10))
except S.TimeoutExpired:print("did not close");a.kill()
# How smooth sport is: fifty pictures a second, and interlaced.
for n,f,x,g in(("p50","testsrc2=s=1280x720:r=50,format=yuv420p",[],"100"),("i25","testsrc2=s=1920x1080:r=50,format=yuv420p,tinterlace=interleave_top",["-flags","+ilme+ildct","-x264-params","tff=1"],"100"),("long","testsrc2=s=1920x1080:r=25,format=yuv420p",["-sc_threshold","0"],"250")):
    ff("-f","lavfi","-i",f,"-f","lavfi","-i","sine","-t","60","-c:v","libx264","-preset","superfast","-b:v","6M","-g",g,"-bf","2",*x,"-c:a","aac","-f","mpegts",f"{w}/{n}.ts")
smooth=S.Popen([sys.executable,w+"/fake_provider.py","19002","smooth"],stdout=S.DEVNULL,stderr=S.DEVNULL);time.sleep(2)
json.dump({"port":8080,"username":"x","password":"y","country":"PT","buffer_dir":".","providers":[{"name":"T","kind":"xtream","url":"http://127.0.0.1:19002","username":"bob","password":"pw"}]},open(home+"/settings.json","w"))
log3=open(shots+"/smooth.log","w");c=S.Popen([exe],env=dict(env,BLOOD_IPTV_AUTOPLAY="1"),stderr=log3,stdout=log3);time.sleep(12);h=window(c.pid);front(h);key(0x49);time.sleep(16);shot("50-fifty");key(0x28);time.sleep(28);shot("51-interlaced");key(0x28);time.sleep(32);shot("52-long-pieces");key(0x28);time.sleep(50);shot("53-bursts");c.kill();smooth.kill()
# Cleaning the picture up: the machine has no graphics chip, so it has to be told to take its time.
smooth=S.Popen([sys.executable,w+"/fake_provider.py","19002","smooth"],stdout=S.DEVNULL,stderr=S.DEVNULL);time.sleep(2);tidied={}
for much in(0,2):
    json.dump({"clean":much},open(home+"/memory.json","w"));log5=open(f"{shots}/clean-{much}.log","w")
    c=S.Popen([exe],env=dict(env,BLOOD_IPTV_AUTOPLAY="1",BLOOD_IPTV_PATIENT="1"),stderr=log5,stdout=log5);time.sleep(14);h=window(c.pid);front(h);key(0x28);time.sleep(12);key(0x20);time.sleep(2);shot(f"54-clean-{much}")
    c.kill();c.wait();log5.close();text=open(f"{shots}/clean-{much}.log",encoding="utf-8",errors="replace").read();print(text);tidied[much]="picture after" in text and "video: " not in text
smooth.kill();print("plays with cleaning off and high:",tidied)
smooth=open(shots+"/smooth.log",encoding="utf-8",errors="replace").read();print(smooth)
waits=[int((re.findall(r"waited (\d+)",l) or [0])[0]) for l in smooth.splitlines() if l.startswith("Bursts: Opened")];print("waits while the video comes in lumps:",waits)
calm=bool(waits) and waits[-1]<=3
json.dump({"port":8080,"username":"x","password":"y","country":"PT","buffer_dir":".","providers":[{"name":"T","kind":"m3u","url":"http://127.0.0.1:19001/list.m3u"}]},open(home+"/settings.json","w"))
log2=open(shots+"/playlist.log","w");b=S.Popen([exe],env=dict(env,BLOOD_IPTV_AUTOPLAY="1"),stderr=log2,stdout=log2);time.sleep(16);h=window(b.pid);front(h);key(0x47);time.sleep(2);shot("30-playlist-guide");b.kill()
# A channel sent as fragmented MP4.
ff("-i",f"{w}/a.ts",*"-t 240 -c copy -bsf:a aac_adtstoasc -f hls -hls_time 4 -hls_list_size 0 -hls_segment_type fmp4 -hls_fmp4_init_filename live_init.mp4".split(),"-hls_segment_filename",f"{w}/live_%03d.m4s",f"{w}/live.m3u8")
boxed=S.Popen([sys.executable,w+"/fake_provider.py","19003","boxed"],stdout=S.DEVNULL,stderr=S.DEVNULL);time.sleep(2)
json.dump({"port":8080,"username":"x","password":"y","buffer_dir":".","providers":[{"name":"T","kind":"m3u","url":"http://127.0.0.1:19003/list.m3u"}]},open(home+"/settings.json","w"))
log4=open(shots+"/boxed.log","w");b=S.Popen([exe],env=dict(env,BLOOD_IPTV_AUTOPLAY="1"),stderr=log4,stdout=log4);time.sleep(16);shot("60-fragmented-mp4");b.kill();boxed.kill();b.wait()
boxed=open(shots+"/boxed.log",encoding="utf-8",errors="replace").read();print(boxed)
fake.kill();log.close();text=open(shots+"/play.log",encoding="utf-8",errors="replace").read();print(text);print(open(shots+"/setup.log").read())
n=text.count("picture after");print("still running:",alive,"pictures:",n);sys.exit(not(alive and all(small.values()) and calm and all(dragged) and all(loose) and n>=10 and "picture after" in boxed and "playing PT: RTP1 HD" in text))
