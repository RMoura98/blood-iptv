import subprocess as S,os,sys,time
w="w"
def clip(n,f,x=[],rate="4M"):
    os.makedirs(f"{w}/{n}",exist_ok=True)
    S.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",f,"-f","lavfi","-i","sine","-t","160","-c:v","libx264","-preset","veryfast","-b:v",rate,"-force_key_frames","expr:gte(t,n_forced*2)","-sc_threshold","0","-bf","2",*x,"-c:a","aac","-f","segment","-segment_time","2","-segment_format","mpegts",f"{w}/{n}/%d.ts"],check=True)
clip("a","testsrc2=s=1280x720:r=25,format=yuv420p")
clip("p50","testsrc2=s=1280x720:r=50,format=yuv420p")
clip("hd50","testsrc2=s=1920x1080:r=50,format=yuv420p",rate="8M")
clip("i25","testsrc2=s=1920x1080:r=50,format=yuv420p,tinterlace=interleave_top",["-flags","+ilme+ildct","-x264-params","tff=1"],"8M")
s=S.Popen([sys.executable,"probe/serve.py",w]);time.sleep(1)
u=lambda c,k:f"http://127.0.0.1:19100/{c}/{k}/x/i.m3u8"
S.run(["probe.exe","seek"]+[u("a",k) for k in ("plain","six","event","eventsix","eventstart","eventslide","eventdate","vod")])
S.run(["probe.exe","run"]+[u(c,"plain") for c in ("a","p50","hd50","i25")])
s.kill()
