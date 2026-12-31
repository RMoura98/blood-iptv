"""The small window that stays on top, on a desktop with a real window manager. Linux only; needs ffmpeg, openbox,
xdotool, wmctrl, x11-utils, ImageMagick and an X display, such as from xvfb-run.
Usage: python3 tests/linux_small.py path/to/blood-iptv-app shots"""
import json,os,re,shutil,subprocess as S,sys,tempfile,time
exe,shots=map(os.path.abspath,sys.argv[1:3]);here=os.path.dirname(os.path.abspath(__file__));w=tempfile.mkdtemp();os.makedirs(shots,exist_ok=True);bad=[]
def clip(n,src):return S.Popen(["ffmpeg","-v","error","-y","-f","lavfi","-i",src+"=s=1280x720:r=25,format=yuv420p","-f","lavfi","-i","sine","-t","120","-c:v","libx264","-preset","ultrafast","-g","50","-c:a","aac","-f","mpegts",f"{w}/{n}.ts"])
assert not any([j.wait() for j in [clip("a","testsrc2"),clip("b","smptebars")]])
shutil.copy(here+"/fake_provider.py",w);home=tempfile.mkdtemp();os.makedirs(home+"/app")
json.dump({"port":8080,"username":"x","password":"y","country":"PT","buffer_dir":".","providers":[dict(name="T",kind="xtream",url="http://127.0.0.1:19005",username="bob",password="pw",max_connections=1)]},open(home+"/app/settings.json","w"))
def sh(*a):return S.run([*map(str,a)],stdout=S.PIPE,stderr=S.DEVNULL,text=True).stdout.strip()
def x(*a):return sh("xdotool",*a)
def shot(n):S.run(["import","-window","root",f"{shots}/{n}.png"])
def until(f,secs=8):
    end=time.time()+secs
    while time.time()<end:
        if f():return True
        time.sleep(.2)
    return False
def check(what,good):
    print("ok  " if good else "FAIL",what,flush=True)
    if not good:bad.append(what)
def size():return tuple(int(n) for n in re.findall(r"(?:WIDTH|HEIGHT)=(\d+)",x("getwindowgeometry","--shell",h)))
def place():return tuple(int(n) for n in re.findall(r"(?:X|Y)=(-?\d+)",x("getwindowgeometry","--shell",h)))
def state():return sh("xprop","-id",h,"_NET_WM_STATE")
def top():return int(sh("xprop","-root","_NET_CLIENT_LIST_STACKING").split(",")[-1].split()[-1],16)==int(h)
def key(k):x("windowactivate","--sync",h);x("key",k);time.sleep(.3)
def picture():return S.run(["import","-window",h,"rgb:-"],stdout=S.PIPE).stdout
def moving():a=picture();time.sleep(1);return a!=picture()
jobs=[S.Popen(["openbox"],stderr=S.DEVNULL),S.Popen([sys.executable,w+"/fake_provider.py","19005"],stdout=S.DEVNULL,stderr=S.DEVNULL)];time.sleep(1)
a=S.Popen([exe],env=dict(os.environ,BLOOD_IPTV_HOME=home+"/app",HOME=home,BLOOD_IPTV_AUTOPLAY="1"),stderr=S.STDOUT,stdout=open(shots+"/small.log","w"));jobs.append(a)
until(lambda:"picture after" in open(shots+"/small.log",errors="replace").read(),20);h=x("search","--onlyvisible","--pid",a.pid).split()[0];time.sleep(1)
usual=size();x("mousemove",300,300);x("mousemove",500,300);time.sleep(.6);shot("70-usual")
key("p");check(f"P makes it small ({size()})",until(lambda:size()==(426,240)));check("it says it is above",until(lambda:"ABOVE" in state()))
other=S.Popen(["display","-size","900x600","xc:navy"],stderr=S.DEVNULL);jobs.append(other);time.sleep(1.5)
o=x("search","--onlyvisible","--class","display").split()[0];x("windowactivate","--sync",o);x("windowraise",o);time.sleep(.5)
check("another window in front stays below it",top());check("the picture runs",moving());shot("71-small")
px,py=place();x("mousemove",px+200,py+100);x("mousemove",px+210,py+110);time.sleep(.8);shot("72-small-controls")
x("windowsize",h,320,180);time.sleep(1);x("mousemove",px+100,py+60);x("mousemove",px+110,py+70);time.sleep(.6);check("the smallest size",size()==(320,180));shot("73-smallest")
px,py=place();x("mousemove",px+160,py+80);time.sleep(.3);x("click",1);time.sleep(1);check("a click pauses",not moving());x("click",1);time.sleep(1);check("and resumes",moving())
x("click",1);time.sleep(.08);x("click",1);check(f"a double click gives the window back ({size()}, was {usual})",until(lambda:size()==usual));check("no longer above",until(lambda:"ABOVE" not in state()));time.sleep(.5);shot("74-back")
key("f");until(lambda:"FULLSCREEN" in state());time.sleep(1);key("p");check("from full screen",until(lambda:size()==(426,240) and "FULLSCREEN" not in state()));shot("75-from-full-screen")
key("f");check("F fills the screen from there",until(lambda:"FULLSCREEN" in state()));time.sleep(1);shot("76-full-screen");key("f");check(f"and back to its own size ({size()})",until(lambda:size()==usual))
sh("wmctrl","-i","-r",h,"-b","add,maximized_vert,maximized_horz");time.sleep(1);big=size();key("p");check(f"from maximised {big}",until(lambda:size()==(426,240)));key("Escape");check(f"maximised again ({size()})",until(lambda:size()==big and "MAXIMIZED" in state()));time.sleep(.5);shot("77-maximised")
check("still running",a.poll() is None)
for j in jobs:j.kill()
print("failed:",bad or "nothing");sys.exit(bool(bad))
