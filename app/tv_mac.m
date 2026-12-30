// The video half of the Mac app. macOS's own player draws into a layer that sits just under
// Blood's transparent interface layer, so controls can float over the picture.
// Every function here is called on the main thread.
#import <AVFoundation/AVFoundation.h>
#import <AppKit/AppKit.h>
#import <CoreGraphics/CoreGraphics.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

typedef struct TvState {
    double pos, start, end; // seconds, on the stream's own clock
    double idle;            // seconds since the mouse last moved
    double date;            // the clock reading the engine stamped on this picture, Unix seconds
    int32_t playing, waiting, failed, ready, visible;
} TvState;

@interface TvView : NSView
@end
@implementation TvView
- (NSView *)hitTest:(NSPoint)p { return nil; } // clicks belong to the interface above
@end

static TvView *view;
static AVPlayer *player;
static AVPlayerLayer *layer;
static double in_l, in_t, in_r, in_b;
static BOOL wanted, started, told; // playing is asked for; the current item has begun

static void place(void) {
    NSView *root = view.superview;
    if (!root) return;
    NSRect b = root.bounds;
    NSRect f = NSMakeRect(in_l, in_b, MAX(0, b.size.width - in_l - in_r), MAX(0, b.size.height - in_t - in_b));
    if (root.isFlipped) f.origin.y = in_t;
    if (!NSEqualRects(view.frame, f)) view.frame = f;
}

int32_t tv_attach(void) {
    if (view.window) return 1;
    for (NSWindow *w in NSApp.windows) {
        for (NSView *v in w.contentView.subviews) {
            if (![NSStringFromClass(v.class) isEqualToString:@"UiMetalView"]) continue;
            view = [[TvView alloc] initWithFrame:NSZeroRect];
            view.wantsLayer = YES;
            view.layer.backgroundColor = NSColor.blackColor.CGColor;
            view.autoresizingMask = NSViewWidthSizable | NSViewHeightSizable;
            player = [AVPlayer new];
            layer = [AVPlayerLayer playerLayerWithPlayer:player];
            layer.videoGravity = AVLayerVideoGravityResizeAspect;
            layer.frame = view.layer.bounds;
            layer.autoresizingMask = kCALayerWidthSizable | kCALayerHeightSizable;
            [view.layer addSublayer:layer];
            view.hidden = YES;
            [w.contentView addSubview:view positioned:NSWindowBelow relativeTo:v];
            w.minSize = NSMakeSize(860, 520);
            return 1;
        }
    }
    return 0;
}

void tv_inset(double l, double t, double r, double b) {
    in_l = l; in_t = t; in_r = r; in_b = b;
    if (view) place();
}

void tv_open(const uint8_t *url, size_t n) {
    if (!player) return;
    NSString *s = [[NSString alloc] initWithBytes:url length:n encoding:NSUTF8StringEncoding];
    NSURL *u = s ? [NSURL URLWithString:s] : nil;
    if (!u) return;
    view.hidden = NO;
    [player replaceCurrentItemWithPlayerItem:[AVPlayerItem playerItemWithURL:u]];
    wanted = YES;
    started = told = NO;
    [player play];
}

void tv_close(void) {
    [player pause];
    [player replaceCurrentItemWithPlayerItem:nil];
    view.hidden = YES;
}

// Lets macOS deliver what is waiting for the main thread, such as the player becoming ready.
void tv_breathe(void) {
    for (int i = 0; i < 16; i++)
        if (CFRunLoopRunInMode(kCFRunLoopDefaultMode, 0, true) != kCFRunLoopRunHandledSource) break;
}

void tv_play(int32_t on) { wanted = on != 0; if (on) [player play]; else [player pause]; }
void tv_mute(int32_t on) { player.muted = on != 0; }

// Keeps the computer from falling asleep, and this app from being slowed down, while recordings are planned.
void tv_awake(int32_t on) {
    static id<NSObject> busy;
    if (on && !busy) busy = [NSProcessInfo.processInfo beginActivityWithOptions:NSActivityUserInitiated reason:@"Recording"];
    if (!on && busy) { [NSProcessInfo.processInfo endActivity:busy]; busy = nil; }
}

void tv_seek(double at) {
    [player seekToTime:CMTimeMakeWithSeconds(at, 600)
       toleranceBefore:CMTimeMakeWithSeconds(1, 1)
        toleranceAfter:CMTimeMakeWithSeconds(1, 1)];
}

static double seconds(CMTime t) { return CMTIME_IS_NUMERIC(t) ? CMTimeGetSeconds(t) : 0; }

void tv_state(TvState *out) {
    *out = (TvState){0};
    out->idle = CGEventSourceSecondsSinceLastEventType(kCGEventSourceStateCombinedSessionState, kCGEventMouseMoved);
    AVPlayerItem *item = player.currentItem;
    if (!item) return;
    place();
    out->pos = seconds(item.currentTime);
    out->date = item.currentDate.timeIntervalSince1970;
    NSValue *range = item.seekableTimeRanges.lastObject;
    if (range) {
        CMTimeRange r = range.CMTimeRangeValue;
        out->start = seconds(r.start);
        out->end = seconds(CMTimeRangeGetEnd(r));
    }
    out->ready = item.status == AVPlayerItemStatusReadyToPlay;
    out->visible = layer.readyForDisplay;
    out->failed = item.status == AVPlayerItemStatusFailed || player.status == AVPlayerStatusFailed;
    if (out->failed && !told) {
        told = YES;
        NSError *e = item.error ?: player.error;
        fprintf(stderr, "player: %s %ld\n", e.domain.UTF8String ?: "?", (long)e.code);
    }
    if (!started && item.status == AVPlayerItemStatusReadyToPlay && layer.readyForDisplay) {
        // The first frame is here and the rest is already on this Mac, so there is no need to
        // wait for the player to fill its own buffer.
        started = YES;
        if (wanted) [player playImmediatelyAtRate:1];
    }
    out->playing = player.rate > 0;
    out->waiting = player.timeControlStatus == AVPlayerTimeControlStatusWaitingToPlayAtSpecifiedRate;
}

// This Mac's time zone at a moment, in seconds ahead of UTC.
int32_t tv_zone(double at) { return (int32_t)[NSTimeZone.localTimeZone secondsFromGMTForDate:[NSDate dateWithTimeIntervalSince1970:at]]; }
