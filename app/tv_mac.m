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
    int32_t playing, waiting, failed, ready, visible, wide, high;
    double shown, missed;   // frames; macOS only tells the missed ones
    double rate, ahead;     // the stream's frames a second, and seconds of video in hand
    int32_t laced;          // sent as half pictures
    double early, late;     // only Windows tells these, and the next two
    int32_t split;
    double torn;
} TvState;

@interface TvView : NSView
@end
@implementation TvView
- (NSView *)hitTest:(NSPoint)p { return nil; } // clicks belong to the interface above
@end

static TvView *view;
static AVPlayer *player;
static AVPlayerLayer *layer;
static CALayer *panel; // the rounded black panel that holds the picture
static double in_l, in_t, in_r, in_b, round_by;
static NSRect before; // the window's place when it last went into full screen
static NSTimeInterval left_at = -100; // when it last began to leave full screen
static BOOL leaving;                  // and whether that is still going on
static BOOL wanted, started, told; // playing is asked for; the current item has begun

static void place(void) {
    NSView *root = view.superview;
    if (!root) return;
    NSRect b = root.bounds;
    if (!NSEqualRects(view.frame, b)) view.frame = b;
    CGRect f = CGRectMake(in_l, in_b, MAX(0, b.size.width - in_l - in_r), MAX(0, b.size.height - in_t - in_b));
    if (CGRectEqualToRect(panel.frame, f) && panel.cornerRadius == round_by) return;
    [CATransaction begin];
    [CATransaction setDisableActions:YES];
    panel.frame = f;
    panel.cornerRadius = round_by;
    layer.frame = panel.bounds;
    [CATransaction commit];
}

int32_t tv_attach(void) {
    if (view.window) return 1;
    for (NSWindow *w in NSApp.windows) {
        for (NSView *v in w.contentView.subviews) {
            if (![NSStringFromClass(v.class) isEqualToString:@"UiMetalView"]) continue;
            view = [[TvView alloc] initWithFrame:NSZeroRect];
            view.wantsLayer = YES;
            view.autoresizingMask = NSViewWidthSizable | NSViewHeightSizable;
            player = [AVPlayer new];
            layer = [AVPlayerLayer playerLayerWithPlayer:player];
            layer.videoGravity = AVLayerVideoGravityResizeAspect;
            panel = [CALayer layer];
            panel.backgroundColor = NSColor.blackColor.CGColor;
            panel.masksToBounds = YES;
            panel.cornerCurve = kCACornerCurveContinuous;
            panel.hidden = YES;
            [panel addSublayer:layer];
            [view.layer addSublayer:panel];
            [w.contentView addSubview:view positioned:NSWindowBelow relativeTo:v];
            w.minSize = NSMakeSize(860, 520);
            NSNotificationCenter *news = NSNotificationCenter.defaultCenter;
            [news addObserverForName:NSWindowWillEnterFullScreenNotification object:w queue:nil usingBlock:^(NSNotification *n) { (void)n; before = w.frame; }];
            [news addObserverForName:NSWindowWillExitFullScreenNotification object:w queue:nil usingBlock:^(NSNotification *n) { (void)n; leaving = YES; left_at = NSProcessInfo.processInfo.systemUptime; }];
            [news addObserverForName:NSWindowDidExitFullScreenNotification object:w queue:nil usingBlock:^(NSNotification *n) { (void)n; leaving = NO; }];
            return 1;
        }
    }
    return 0;
}

void tv_inset(double l, double t, double r, double b, double radius, int32_t rgb) {
    in_l = l; in_t = t; in_r = r; in_b = b; round_by = radius;
    if (!view) return;
    static int32_t painted = -1;
    if (painted != rgb) {
        painted = rgb;
        view.layer.backgroundColor = [NSColor colorWithSRGBRed:(rgb >> 16 & 255) / 255.0 green:(rgb >> 8 & 255) / 255.0 blue:(rgb & 255) / 255.0 alpha:1].CGColor;
    }
    place();
}

void tv_open(const uint8_t *url, size_t n) {
    if (!player) return;
    NSString *s = [[NSString alloc] initWithBytes:url length:n encoding:NSUTF8StringEncoding];
    NSURL *u = s ? [NSURL URLWithString:s] : nil;
    if (!u) return;
    panel.hidden = NO;
    [player replaceCurrentItemWithPlayerItem:[AVPlayerItem playerItemWithURL:u]];
    wanted = YES;
    started = told = NO;
    [player play];
}

void tv_close(void) {
    [player pause];
    [player replaceCurrentItemWithPlayerItem:nil];
    panel.hidden = YES;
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

// The small window that stays on top.
static BOOL small;
static NSRect usual, corner; // the window's own place, and where the small one was last
static NSWindowCollectionBehavior habits;
static NSPoint held_at, held_from;
static BOOL held, carried;

int32_t tv_small(int32_t on) {
    NSWindow *w = view.window;
    if (!w) return 0;
    if (small == (on != 0)) return 1;
    NSWindowButton lights[] = { NSWindowCloseButton, NSWindowMiniaturizeButton, NSWindowZoomButton };
    if (on) {
        // Full screen ends with an animation, and the window can't change before that is over.
        NSTimeInterval now = NSProcessInfo.processInfo.systemUptime;
        if (leaving && now - left_at < 5) return 0;
        if (w.styleMask & NSWindowStyleMaskFullScreen) { leaving = YES; left_at = now; [w toggleFullScreen:nil]; return 0; }
        BOOL active = NSApp.active;
        // macOS doesn't always give a window its last size back after full screen.
        usual = now - left_at < 5 && !NSIsEmptyRect(before) ? before : w.frame;
        habits = w.collectionBehavior;
        // Only an app without a Dock icon may show a window over another app in full screen.
        [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
        w.collectionBehavior = NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorFullScreenAuxiliary;
        w.level = NSFloatingWindowLevel;
        w.minSize = NSMakeSize(320, 180);
        NSRect all = (w.screen ?: NSScreen.mainScreen).visibleFrame;
        w.maxSize = NSMakeSize(all.size.width * .6, all.size.width * .6 * 9 / 16);
        BOOL seen = NO;
        for (NSScreen *s in NSScreen.screens) seen = seen || NSContainsRect(s.visibleFrame, corner);
        if (!seen || NSIsEmptyRect(corner)) corner = NSMakeRect(NSMaxX(all) - 426 - 24, NSMinY(all) + 24, 426, 240);
        for (int i = 0; i < 3; i++) [w standardWindowButton:lights[i]].hidden = YES;
        small = YES;
        [w setFrame:corner display:YES];
        w.contentAspectRatio = NSMakeSize(16, 9);
        [w orderFrontRegardless];
        // Without its Dock icon the app loses the keyboard to the next one, a moment later, so it is taken back.
        if (active) {
            [NSApp activateIgnoringOtherApps:YES];
            [w makeKeyWindow];
            dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 250 * NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
                if (!small || NSApp.active) return;
                [NSApp activateIgnoringOtherApps:YES];
                [w makeKeyWindow];
            });
        }
    } else {
        corner = w.frame;
        small = held = NO;
        w.resizeIncrements = NSMakeSize(1, 1); // which also lets go of the fixed shape
        w.maxSize = NSMakeSize(FLT_MAX, FLT_MAX);
        w.level = NSNormalWindowLevel;
        w.collectionBehavior = habits;
        for (int i = 0; i < 3; i++) [w standardWindowButton:lights[i]].hidden = NO;
        [w setFrame:usual display:YES];
        w.minSize = NSMakeSize(860, 520);
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        [NSApp activateIgnoringOtherApps:YES];
        [w makeKeyAndOrderFront:nil];
    }
    place();
    return 1;
}

int32_t tv_carry(int32_t step) {
    NSWindow *w = view.window;
    if (!w || !small) return 0;
    NSPoint p = NSEvent.mouseLocation;
    if (step == 0) { held = YES; carried = NO; held_at = p; held_from = w.frame.origin; }
    if (!held) return 0;
    double x = p.x - held_at.x, y = p.y - held_at.y;
    if (fabs(x) + fabs(y) > 4) carried = YES;
    if (carried) [w setFrameOrigin:NSMakePoint(held_from.x + x, held_from.y + y)];
    if (step == 2) held = NO;
    return carried;
}

static double seconds(CMTime t) { return CMTIME_IS_NUMERIC(t) ? CMTimeGetSeconds(t) : 0; }

void tv_state(TvState *out) {
    *out = (TvState){0};
    out->idle = CGEventSourceSecondsSinceLastEventType(kCGEventSourceStateCombinedSessionState, kCGEventMouseMoved);
    // The small window lies over other work, where the mouse moves all the time.
    if (small && !held && !NSMouseInRect(NSEvent.mouseLocation, view.window.frame, NO)) out->idle = 1000;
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
    out->wide = (int32_t)item.presentationSize.width;
    out->high = (int32_t)item.presentationSize.height;
    out->missed = MAX(0, item.accessLog.events.lastObject.numberOfDroppedVideoFrames);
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
void tv_browse(const uint8_t *url, size_t n) {
    NSString *s = [[NSString alloc] initWithBytes:url length:n encoding:NSUTF8StringEncoding];
    NSURL *to = s ? [NSURL URLWithString:s] : nil;
    if (to) [NSWorkspace.sharedWorkspace openURL:to];
}
// macOS decodes HEVC by itself, but its player takes no MPEG-2 streams.
// macOS shows it again by itself as soon as the mouse moves.
void tv_pointer(int32_t on) { [NSCursor setHiddenUntilMouseMoves:!on]; }
int32_t tv_plays(int32_t kind) { return kind != 0x01 && kind != 0x02; }
uint64_t tv_picture(uint64_t window, int32_t w, int32_t h) { return 0; } // only Linux needs it
int32_t tv_zone(double at) { return (int32_t)[NSTimeZone.localTimeZone secondsFromGMTForDate:[NSDate dateWithTimeIntervalSince1970:at]]; }
void tv_clean(int32_t much) { (void)much; } // macOS lets nobody at the pictures of a live stream
void tv_halves(int32_t on) { (void)on; } // macOS sees to it itself
