import subprocess as S,os,sys,time
w="w"
def clip(n,f,x=[],rate="4M"):
    os.makedirs(f"{w}/{n}",exist_ok=True)
    S.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",f,"-f","lavfi","-i","sine","-t","160","-c:v","libx264","-preset","veryfast","-b:v",rate,"-force_key_frames","expr:gte(t,n_forced*2)","-sc_threshold","0","-bf","2",*x,"-c:a","aac","-f","segment","-segment_time","2","-segment_format","mpegts",f"{w}/{n}/%d.ts"],check=True)
clip("a","testsrc2=s=1280x720:r=25,format=yuv420p")
s=S.Popen([sys.executable,"probe/serve.py",w]);time.sleep(1)
u=lambda c,k:f"http://127.0.0.1:19100/{c}/{k}/x/i.m3u8"
S.run(["ffmpeg","-v","error","-y","-i","concat:"+"|".join(f"w/a/{i}.ts" for i in range(40)),"-c","copy","-f","mpegts","w/a/whole.ts"]);S.run(["ffmpeg","-v","error","-y","-i","w/a/whole.ts","-c","copy","-movflags","+faststart","w/a/whole.mp4"])
S.run(["probe.exe","seek"]+[u("a",k) for k in ("grow","growstart","growpad1800start","growpad3600start","growpad60bigstart","growpad1800")])
q=[u("a",k) for k in ("plain","growstart","grow","growstart")]+["http://127.0.0.1:19100/a/whole.ts","http://127.0.0.1:19100/a/whole.mp4"]
S.run(["probe.exe","quick"]+q)
S.run(["probe.exe","quick"]+[x.replace("/x/","/y/") for x in q],env=dict(os.environ,RT="1"))
s.kill()
