import subprocess as S,os,sys
def clip(n,f,extra=[],vf=[]):
    S.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",f+",format=yuv420p","-f","lavfi","-i","sine","-t","90",*vf,"-c:v","libx264","-preset","veryfast","-b:v","8M",*extra,"-c:a","aac",n],check=True)
clip("i576.ts","testsrc2=s=720x576:r=50",["-flags","+ilme+ildct","-x264-params","tff=1"],["-vf","tinterlace=interleave_top,fieldorder=tff","-pix_fmt","yuv420p","-stream_loop","0"])
os.makedirs("shots",exist_ok=True);open("shots/x","w").write("x")
sys.exit(S.run(["smooth-test.exe",os.path.abspath("i576.ts"),"0"],timeout=200).returncode)
