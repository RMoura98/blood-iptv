import AVFoundation
import AppKit
import VideoToolbox
for (n, c) in [("HEVC", kCMVideoCodecType_HEVC), ("MPEG2", kCMVideoCodecType_MPEG2Video), ("H264", kCMVideoCodecType_H264)] { print(n, "hardware:", VTIsHardwareDecodeSupported(c)) }
setbuf(stdout, nil)
let app = NSApplication.shared
app.setActivationPolicy(.regular)
let win = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 640, height: 360), styleMask: [.titled], backing: .buffered, defer: false)
win.contentView!.wantsLayer = true
win.makeKeyAndOrderFront(nil)
for u in CommandLine.arguments.dropFirst() {
    print("===", u)
    let item = AVPlayerItem(url: URL(string: u)!)
    let p = AVPlayer(playerItem: item); p.isMuted = true
    let layer = AVPlayerLayer(player: p); layer.frame = win.contentView!.bounds
    win.contentView!.layer!.addSublayer(layer)
    let out = AVPlayerItemVideoOutput(pixelBufferAttributes: nil); item.add(out)
    p.play()
    var frames = 0
    for k in 1...80 {
        RunLoop.main.run(until: Date().addingTimeInterval(0.2))
        let t = item.currentTime()
        if out.hasNewPixelBuffer(forItemTime: t), out.copyPixelBuffer(forItemTime: t, itemTimeForDisplay: nil) != nil { frames += 1 }
        if k % 20 == 0 { print("  t=\(t.seconds) status=\(item.status.rawValue) ready=\(layer.isReadyForDisplay) size=\(item.presentationSize) frames=\(frames) err=\(String(describing: item.error as NSError?).prefix(300))") }
    }
    for e in item.errorLog()?.events ?? [] { print("  log", e.errorStatusCode, e.errorComment ?? "") }
    layer.removeFromSuperlayer(); p.replaceCurrentItem(with: nil)
}
