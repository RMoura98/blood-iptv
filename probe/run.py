import subprocess as S,os,time,threading
from PIL import ImageGrab
def clip(n,f,extra=[],vf=[]):
    S.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",f+",format=yuv420p","-f","lavfi","-i","sine","-t","40",*vf,"-c:v","libx264","-preset","veryfast","-b:v","8M",*extra,"-c:a","aac",n],check=True)
clip("p50.mp4","testsrc2=s=1280x720:r=50");clip("full25.mp4","testsrc2=s=1920x1080:r=25")
clip("i25.ts","testsrc2=s=1920x1080:r=50",["-flags","+ilme+ildct","-x264-params","tff=1"],["-vf","tinterlace=interleave_top,fieldorder=tff"])
os.makedirs("shots",exist_ok=True)
for f in("p50.mp4","full25.mp4","i25.ts"):
    print("==",f,flush=True);p=S.Popen(["smooth-test.exe",os.path.abspath(f),"8"])
    for k in range(9):
        time.sleep(3.3)
        if p.poll() is None and f!="p50.mp4":ImageGrab.grab().save(f"shots/{f[:3]}-{k}.png")
    p.wait(60)
