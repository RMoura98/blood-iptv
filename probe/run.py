import subprocess as S,os,time,threading
from PIL import ImageGrab
def clip(n,f,extra=[],vf=[]):
    S.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",f+",format=yuv420p","-f","lavfi","-i","sine","-t","40",*vf,"-c:v","libx264","-preset","veryfast","-b:v","8M",*extra,"-c:a","aac",n],check=True)
clip("i25.ts","testsrc2=s=1920x1080:r=50",["-flags","+ilme+ildct","-x264-params","tff=1"],["-vf","tinterlace=interleave_top,fieldorder=tff","-pix_fmt","yuv420p"])
clip("i576.ts","testsrc2=s=720x576:r=50,scroll=h=0.008",["-flags","+ilme+ildct","-x264-params","tff=1"],["-vf","tinterlace=interleave_top,fieldorder=tff","-pix_fmt","yuv420p"])
clip("p576.ts","testsrc2=s=720x576:r=25")
os.makedirs("shots",exist_ok=True)
for f in("i576.ts","i25.ts","p576.ts"):
    print("==",f,flush=True);p=S.Popen(["smooth-test.exe",os.path.abspath(f),"8"],env=dict(os.environ,BLOOD_IPTV_PATIENT="1"))
    for k in range(1):
        time.sleep(2)
        if p.poll() is None and f!="p50.mp4":ImageGrab.grab().save(f"shots/{f[:4]}-{k}.png")
    p.wait(60)
