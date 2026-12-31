import subprocess as S,os,sys
def clip(n,f,extra=[],vf=[]):
    S.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",f+",format=yuv420p","-f","lavfi","-i","sine","-t","40",*vf,"-c:v","libx264","-preset","veryfast","-b:v","8M",*extra,"-c:a","aac",n],check=True)
clip("i25.ts","testsrc2=s=1920x1080:r=50",["-flags","+ilme+ildct","-x264-params","tff=1"],["-vf","tinterlace=interleave_top,fieldorder=tff","-pix_fmt","yuv420p"])
clip("p720.ts","testsrc2=s=1280x720:r=25")
os.makedirs("shots",exist_ok=True);open("shots/x","w").write("x")
bad=0
for patient in("1",""):
    e=dict(os.environ);e.pop("BLOOD_IPTV_PATIENT",0)
    if patient:e["BLOOD_IPTV_PATIENT"]="1"
    print("== patient",patient,flush=True);p=S.Popen(["smooth-test.exe",os.path.abspath("i25.ts"),"60",os.path.abspath("p720.ts")],env=e)
    try:print("exit",p.wait(300),flush=True);bad|=p.returncode!=0
    except S.TimeoutExpired:print("HUNG",flush=True);p.kill();bad=1
sys.exit(bad)
