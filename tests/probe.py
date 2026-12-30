import functools,http.server,os,re,subprocess as S,sys,tempfile,threading
probe=os.path.abspath(sys.argv[1]);w=tempfile.mkdtemp()
def ff(*a):S.run(["ffmpeg","-v","error","-y",*a],check=True)
V=["-f","lavfi","-i","testsrc2=s=1280x720:r=25,format=yuv420p","-f","lavfi","-i","sine=440:r=48000","-t","16"]
X={"h264":["-c:v","libx264","-preset","ultrafast"],"hevc":["-c:v","libx265","-preset","ultrafast","-x265-params","log-level=error:repeat-headers=1","-tag:v","hvc1"],"mpeg2":["-c:v","mpeg2video","-b:v","6M"]}
for n,v,a in(("h264","h264","aac"),("h264mp2","h264","mp2"),("hevc","hevc","aac"),("hevcmp2","hevc","mp2"),("hevcac3","hevc","ac3"),("mpeg2","mpeg2","mp2"),("mpeg2aac","mpeg2","aac")):
    for k,e in(("ts","ts"),("fmp4","m4s")):
        d=f"{w}/{n}-{k}";os.mkdir(d)
        x=[y for y in X[v] if not(k=="ts" and y in("-tag:v","hvc1"))]
        try:ff(*V,*x,"-g","50","-bf","2","-c:a",a,"-hls_time","2","-hls_playlist_type","vod","-hls_segment_type","mpegts" if k=="ts" else "fmp4","-hls_segment_filename",f"{d}/%d.{e}",f"{d}/x.m3u8")
        except S.CalledProcessError as r:print("ffmpeg can't",n,k,r.returncode)
def mix(name,*seq):
    os.mkdir(f"{w}/{name}");o="#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-TARGETDURATION:6\n#EXT-X-MEDIA-SEQUENCE:0\n"
    for i,(d,r) in enumerate(seq):
        if i:o+="#EXT-X-DISCONTINUITY\n"
        if d.endswith("fmp4"):o+=f'#EXT-X-MAP:URI="/{d}/init.mp4"\n'
        elif name.endswith("map"):o+=f'#EXT-X-MAP:URI="/{d}/init.ts"\n';open(f"{w}/{d}/init.ts","wb").write(open(f"{w}/{d}/0.ts","rb").read()[188:564])
        for k in r:o+=f"#EXTINF:2.0,\n/{d}/{k}.{'ts' if d.endswith('ts') else 'm4s'}\n"
    open(f"{w}/{name}/x.m3u8","w").write(o+"#EXT-X-ENDLIST\n")
mix("mix-ts-hevc",("h264-ts",range(2)),("hevc-fmp4",range(2,6)))
mix("mix-ts-h264",("h264-ts",range(2)),("h264-fmp4",range(2,6)))
mix("mix-hevc-h264",("hevc-fmp4",range(2)),("h264-fmp4",range(2,6)))
mix("mix-hevc-ts",("hevc-fmp4",range(2)),("h264-ts",range(2,6)))
mix("mix-hevc-ts-map",("hevc-fmp4",range(2)),("h264-ts",range(2,6)))
mix("mix-ts-hevc-ts-map",("h264-ts",range(1)),("hevc-fmp4",range(1,3)),("h264-ts",range(3,6)))
mix("mix-fh264-ts",("h264-fmp4",range(2)),("h264-ts",range(2,6)))
mix("mix-ts-fh264-ts",("h264-ts",range(1)),("h264-fmp4",range(1,3)),("h264-ts",range(3,6)))
mix("mix-ts-hevc-ts",("h264-ts",range(1)),("hevc-fmp4",range(1,3)),("h264-ts",range(3,6)))
class H(http.server.SimpleHTTPRequestHandler):
    extensions_map={"":"application/octet-stream",".m3u8":"application/vnd.apple.mpegurl",".ts":"video/mp2t",".m4s":"video/mp4",".mp4":"video/mp4"}
    def log_message(s,*a):pass
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1",19100),functools.partial(H,directory=w)).serve_forever,daemon=True).start()
urls=[f"http://127.0.0.1:19100/{d}/x.m3u8" for d in sorted(os.listdir(w)) if d.startswith(os.environ.get("ONLY","")) and os.path.exists(f"{w}/{d}/x.m3u8")]
q=[S.Popen([probe,*urls[k::3]],stdout=open(f"{w}/{k}.log","w"),stderr=S.STDOUT) for k in range(3)]
for x in q:x.wait()
for k in range(3):print(open(f"{w}/{k}.log",errors="replace").read())
