import subprocess as S
def clip(n,size,r,extra=[]):
    S.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",f"testsrc2=s={size}:r={r},format=yuv420p","-f","lavfi","-i","sine","-t","60","-c:v","libx264","-preset","veryfast","-b:v","5M",*extra,"-c:a","aac",n],check=True)
clip("p25.mp4","1280x720",25);clip("p50.mp4","1280x720",50);clip("full25.mp4","1920x1080",25);clip("i25.ts","1920x1080",25,["-flags","+ilme+ildct"])
import os
for f in("p25.mp4","p50.mp4","full25.mp4","i25.ts"):
    print("==",f,flush=True);S.run(["smooth-test.exe",os.path.abspath(f),"12"],timeout=200)
