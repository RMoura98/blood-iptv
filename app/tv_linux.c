// The video half of the Linux app. Linux has no player of its own, so this uses mpv's (libmpv).
// Blood's window can't be see-through here, so instead of a layer under it, every frame becomes a
// picture that the interface draws first and puts its controls on.
// A thread of its own draws the frames; everything else is called on the main thread.
#include <dbus/dbus.h>
#include <math.h>
#include <mpv/client.h>
#include <mpv/render.h>
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <xcb/xcb.h>

typedef struct TvState {
    double pos, start, end; // seconds since the start of the file or connection
    double idle;            // the app works these two out
    double date;
    int32_t playing, waiting, failed, ready, visible, wide, high;
    double shown, missed;   // frames
    double rate, ahead;     // the stream's frames a second, and seconds of video in hand
    int32_t laced;          // sent as half pictures
    double early, late;     // only Windows tells these, and the next two
    int32_t split;
    double torn;
} TvState;

// From Blood's own window code.
extern uint64_t blood_ui_image(uint64_t host, uint64_t image, const uint8_t *rgba, uint64_t len, uint64_t w, uint64_t h);
extern void blood_linux_wake_ui(void);

typedef struct { uint8_t *px; size_t room; int w, h; } Sheet;

static mpv_handle *mpv;
static mpv_render_context *pen;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t poke = PTHREAD_COND_INITIALIZER;
static bool poked, fresh;       // mpv has news for the thread; the thread has a frame for the window
static int room_w, room_h;      // pixels there are for the picture
static Sheet done, spare;       // the newest frame, and the one before it
static double drawn;
static uint64_t image;
static bool broken, opening, ready, visible, failed, ended, stopped = true;
static char now_open[1024];
static bool steady;             // a connection that never jumps, whatever clock the pieces carry
static double last, elapsed;

static double flag(const char *name) { int v = 0; mpv_get_property(mpv, name, MPV_FORMAT_FLAG, &v); return v; }
static double number(const char *name) {
    double v = 0;
    return mpv_get_property(mpv, name, MPV_FORMAT_DOUBLE, &v) >= 0 && isfinite(v) ? v : 0;
}

static void on_news(void *ctx) {
    (void)ctx;
    pthread_mutex_lock(&lock);
    poked = true;
    pthread_cond_signal(&poke);
    pthread_mutex_unlock(&lock);
}

static void *draw_frames(void *ctx) {
    (void)ctx;
    int had_w = 0, had_h = 0;
    for (;;) {
        pthread_mutex_lock(&lock);
        while (!poked) pthread_cond_wait(&poke, &lock);
        poked = false;
        int w = room_w, h = room_h;
        pthread_mutex_unlock(&lock);
        bool frame = mpv_render_context_update(pen) & MPV_RENDER_UPDATE_FRAME;
        if (w < 2 || h < 2 || (!frame && w == had_w && h == had_h)) continue;
        size_t stride = ((size_t)w * 4 + 63) & ~(size_t)63, need = (size_t)w * 4 * h;
        // Rows are drawn 64-byte aligned, which is faster, then closed up in place.
        if (spare.room < stride * h) {
            free(spare.px);
            spare.room = stride * h;
            spare.px = aligned_alloc(64, spare.room);
            if (!spare.px) { spare.room = 0; continue; }
        }
        int size[2] = { w, h }, one = 1;
        mpv_render_param how[] = {
            { MPV_RENDER_PARAM_SW_SIZE, size }, { MPV_RENDER_PARAM_SW_FORMAT, "rgb0" }, { MPV_RENDER_PARAM_SW_STRIDE, &stride },
            { MPV_RENDER_PARAM_SW_POINTER, spare.px }, { MPV_RENDER_PARAM_BLOCK_FOR_TARGET_TIME, &one }, { 0 },
        };
        if (mpv_render_context_render(pen, how) < 0) continue;
        had_w = w;
        had_h = h;
        for (int y = 1; stride != (size_t)w * 4 && y < h; y++) memmove(spare.px + (size_t)y * w * 4, spare.px + y * stride, (size_t)w * 4);
        for (size_t i = 3; i < need; i += 4) spare.px[i] = 255;
        spare.w = w;
        spare.h = h;
        pthread_mutex_lock(&lock);
        Sheet t = done; done = spare; spare = t;
        fresh = true;
        if (frame) drawn++;
        pthread_mutex_unlock(&lock);
        blood_linux_wake_ui();
    }
    return NULL;
}

int32_t tv_attach(void) {
    if (mpv || broken) return 1;
    broken = true;
    mpv = mpv_create();
    if (!mpv) { fprintf(stderr, "player: mpv didn't start\n"); return 1; }
    static const char *const set[][2] = {
        { "config", "no" }, { "terminal", "no" }, { "idle", "yes" }, { "vo", "libmpv" }, { "ytdl", "no" }, { "load-scripts", "no" }, { "osc", "no" },
        { "osd-level", "0" }, { "input-default-bindings", "no" }, { "input-vo-keyboard", "no" }, { "sid", "no" }, { "keep-open", "yes" },
        { "audio-client-name", "Blood IPTV" }, { "audio-fallback-to-null", "yes" },
        // The video chip decodes when it can. Frames come back to memory, since the window needs them there.
        { "hwdec", "auto-copy-safe" }, { "sws-scaler", "bilinear" }, { "sws-fast", "yes" }, { "zimg-fast", "yes" },
        // Sport is often sent interlaced; frames that aren't pass through untouched.
        { "vf", "lavfi=[bwdif=mode=send_field:deint=interlaced]" },
        // The engine on this computer already keeps an hour, so little is kept here.
        { "cache", "yes" }, { "demuxer-max-bytes", "48MiB" }, { "demuxer-max-back-bytes", "24MiB" }, { "cache-pause-initial", "no" }, { "cache-pause-wait", "1" },
        { "demuxer-lavf-analyzeduration", "2" }, { "network-timeout", "40" },
    };
    for (size_t i = 0; i < sizeof(set) / sizeof(*set); i++)
        if (mpv_set_option_string(mpv, set[i][0], set[i][1]) < 0) fprintf(stderr, "player: this mpv doesn't know %s\n", set[i][0]);
    mpv_render_param how[] = { { MPV_RENDER_PARAM_API_TYPE, MPV_RENDER_API_TYPE_SW }, { 0 } };
    int e = mpv_initialize(mpv);
    if (e >= 0) e = mpv_render_context_create(&pen, mpv, how);
    pthread_t t;
    if (e < 0 || pthread_create(&t, NULL, draw_frames, NULL)) { fprintf(stderr, "player: %s\n", mpv_error_string(e)); return 1; }
    pthread_detach(t);
    mpv_render_context_set_update_callback(pen, on_news, NULL);
    broken = false;
    return 1;
}

// The picture's place comes with `tv_picture`, and the interface paints what is around it.
void tv_inset(double l, double t, double r, double b, double radius, int32_t rgb) { (void)l; (void)t; (void)r; (void)b; (void)radius; (void)rgb; }

// Hands the newest frame to the window, drawn for a space of `w` by `h` pixels. Returns the
// picture's number, with bit 32 set when it changed.
uint64_t tv_picture(uint64_t host, int32_t w, int32_t h) {
    if (broken || !mpv) return 0;
    static int from_w, from_h, cut_w, cut_h;
    int nx = from_w, ny = from_h;
    pthread_mutex_lock(&lock);
    // Never larger than the video itself: the graphics card can do the stretching.
    if (nx > 0 && ny > 0 && w > 0 && h > 0) {
        double fit = fmin((double)w / nx, (double)h / ny);
        if (fit > 1) { w = (int32_t)lround(w / fit); h = (int32_t)lround(h / fit); }
    }
    if (w != room_w || h != room_h) { room_w = w; room_h = h; poked = true; pthread_cond_signal(&poke); }
    bool new = fresh && !opening;
    if (new) {
        fresh = false;
        uint64_t got = blood_ui_image(host, image, done.px, (uint64_t)done.w * done.h * 4, done.w, done.h);
        if (got) image = got; else new = false;
    }
    pthread_mutex_unlock(&lock);
    if (new) {
        // Asking mpv takes a moment, so only about once a second.
        static unsigned n;
        if (n++ % 25 == 0 || !from_w) { cut_w = (int)number("dwidth"); cut_h = (int)number("dheight"); from_w = cut_w; from_h = cut_h; }
    }
    return image | (new ? 1ull << 32 : 0);
}

static void tell(const char **words) {
    int e = mpv_command_async(mpv, 0, words);
    if (e < 0) fprintf(stderr, "player: %s: %s\n", words[0], mpv_error_string(e));
}

void tv_play(int32_t on) {
    int pause = !on;
    if (!broken && mpv) mpv_set_property_async(mpv, 0, "pause", MPV_FORMAT_FLAG, &pause);
}

void tv_open(const uint8_t *url, size_t n) {
    if (broken || !mpv || n >= sizeof(now_open)) return;
    // The same channel from another moment: the last frame stays until the new ones come.
    size_t name = strcspn(now_open, "?");
    bool same = !stopped && name > 0 && name <= n && !memcmp(now_open, url, name) && (name == n || url[name] == '?');
    memcpy(now_open, url, n);
    now_open[n] = 0;
    steady = strstr(now_open, ".ts?from=") != NULL;
    opening = true;
    stopped = ready = failed = ended = false;
    if (!same) visible = false;
    last = -1;
    elapsed = 0;
    const char *words[] = { "loadfile", now_open, "replace", NULL };
    tell(words);
    tv_play(1);
}

void tv_close(void) {
    if (broken || !mpv) return;
    stopped = true;
    opening = ready = visible = failed = ended = false;
    const char *words[] = { "stop", NULL };
    tell(words);
}

void tv_clean(int32_t much) { (void)much; } // only Windows can
void tv_halves(int32_t on) { (void)on; } // mpv sees to it itself
void tv_breathe(void) {} // Blood's own loop already delivers the window's messages.
void tv_mute(int32_t on) { int v = on != 0; if (!broken && mpv) mpv_set_property_async(mpv, 0, "mute", MPV_FORMAT_FLAG, &v); }

void tv_seek(double at) {
    if (broken || !mpv || steady) return;
    char to[40];
    snprintf(to, sizeof(to), "%.3f", at);
    const char *words[] = { "seek", to, "absolute", NULL };
    tell(words);
}

static void hear(void) {
    for (;;) {
        mpv_event *e = mpv_wait_event(mpv, 0);
        if (e->event_id == MPV_EVENT_NONE) return;
        // News about the last file can still arrive after the next one was asked for.
        if (e->event_id == MPV_EVENT_START_FILE) opening = false;
        if (opening || stopped) continue;
        if (e->event_id == MPV_EVENT_FILE_LOADED) ready = true;
        if (e->event_id == MPV_EVENT_PLAYBACK_RESTART) visible = true;
        if (e->event_id == MPV_EVENT_END_FILE) {
            mpv_event_end_file *why = e->data;
            ended = true;
            if (why->reason == MPV_END_FILE_REASON_ERROR) {
                failed = true;
                fprintf(stderr, "player: %s\n", mpv_error_string(why->error));
            }
        }
    }
}

static void screen_on(bool on);

void tv_state(TvState *out) {
    *out = (TvState){ 0 };
    if (broken) out->failed = 1;
    if (broken || !mpv) return;
    hear();
    if (stopped) { screen_on(false); return; }
    out->failed = failed;
    out->ready = ready;
    out->visible = visible;
    bool over = ended || flag("eof-reached");
    if (ready) {
        double at = number("time-pos");
        if (steady) {
            // Another copy of a channel carries another clock. What counts is how much has played.
            double step = last < 0 ? at : at - last;
            if (step > 0 && step < 3) elapsed += step;
            last = at;
            at = elapsed;
        }
        out->pos = at;
        out->end = steady ? at : number("duration");
        out->wide = (int32_t)number("width");
        out->high = (int32_t)number("height");
        out->missed = number("frame-drop-count") + number("decoder-frame-drop-count");
        out->waiting = flag("paused-for-cache") != 0;
        // Radio has no picture.
        if (visible && !out->wide) out->visible = 0;
    }
    pthread_mutex_lock(&lock);
    out->shown = drawn;
    pthread_mutex_unlock(&lock);
    out->playing = !over && !flag("pause");
    screen_on(out->playing && out->visible);
}

// Asks the desktop for something over D-Bus. A desktop that doesn't answer is no reason to stop.
static DBusMessage *ask(DBusBusType bus, const char *name, const char *path, const char *face, const char *what, int first, ...) {
    static DBusConnection *line[2];
    int k = bus == DBUS_BUS_SYSTEM;
    if (!line[k]) {
        line[k] = dbus_bus_get_private(bus, NULL);
        if (!line[k]) return NULL;
        dbus_connection_set_exit_on_disconnect(line[k], FALSE);
    }
    DBusMessage *m = dbus_message_new_method_call(name, path, face, what), *back = NULL;
    if (!m) return NULL;
    va_list more;
    va_start(more, first);
    if (dbus_message_append_args_valist(m, first, more)) back = dbus_connection_send_with_reply_and_block(line[k], m, 300, NULL);
    va_end(more);
    dbus_message_unref(m);
    return back;
}

static const char *const me = "Blood IPTV";

// Keeps the screen from going dark while something plays.
static void screen_on(bool on) {
    static bool is;
    static uint32_t ticket;
    if (is == on) return;
    is = on;
    static const char *const who = "org.freedesktop.ScreenSaver", *const where = "/org/freedesktop/ScreenSaver";
    static const char *const why = "Playing video";
    DBusMessage *back = NULL;
    if (on) {
        back = ask(DBUS_BUS_SESSION, who, where, who, "Inhibit", DBUS_TYPE_STRING, &me, DBUS_TYPE_STRING, &why, DBUS_TYPE_INVALID);
        if (!back || !dbus_message_get_args(back, NULL, DBUS_TYPE_UINT32, &ticket, DBUS_TYPE_INVALID)) ticket = 0;
    } else if (ticket) {
        back = ask(DBUS_BUS_SESSION, who, where, who, "UnInhibit", DBUS_TYPE_UINT32, &ticket, DBUS_TYPE_INVALID);
        ticket = 0;
    }
    if (back) dbus_message_unref(back);
}

// Keeps the computer from falling asleep while recordings are planned: for as long as this file is open.
void tv_awake(int32_t on) {
    static int hold = -1;
    static bool is;
    if (is == (on != 0)) return;
    is = on != 0;
    if (!is) { if (hold >= 0) close(hold); hold = -1; return; }
    static const char *const what = "sleep:idle", *const why = "Recording", *const how = "block";
    DBusMessage *back = ask(DBUS_BUS_SYSTEM, "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "Inhibit",
        DBUS_TYPE_STRING, &what, DBUS_TYPE_STRING, &me, DBUS_TYPE_STRING, &why, DBUS_TYPE_STRING, &how, DBUS_TYPE_INVALID);
    if (!back) return;
    if (!dbus_message_get_args(back, NULL, DBUS_TYPE_UNIX_FD, &hold, DBUS_TYPE_INVALID)) hold = -1;
    dbus_message_unref(back);
}

static uint32_t name_of(xcb_connection_t *x, const char *s) {
    xcb_intern_atom_reply_t *r = xcb_intern_atom_reply(x, xcb_intern_atom(x, 0, (uint16_t)strlen(s), s), NULL);
    uint32_t a = r ? r->atom : 0;
    free(r);
    return a;
}

static bool holds(xcb_connection_t *x, xcb_window_t w, uint32_t what, uint32_t value) {
    xcb_get_property_reply_t *r = xcb_get_property_reply(x, xcb_get_property(x, 0, w, what, XCB_ATOM_ANY, 0, 64), NULL);
    bool found = false;
    if (r && r->format == 32) for (int i = 0; i < xcb_get_property_value_length(r) / 4; i++) found = found || ((uint32_t *)xcb_get_property_value(r))[i] == value;
    free(r);
    return found;
}

// A maximised window can't be made small, and Blood's window code has no way to end that. So this
// asks the desktop, over a connection of its own. The rest is done in `resize_linux`.
int32_t tv_small(int32_t on) {
    static bool was; // maximised before
    static int asked;
    if (!on && !was) return 1;
    int main_screen = 0, still = 0;
    xcb_connection_t *x = xcb_connect(NULL, &main_screen);
    if (xcb_connection_has_error(x)) { xcb_disconnect(x); return 1; }
    xcb_screen_iterator_t s = xcb_setup_roots_iterator(xcb_get_setup(x));
    while (main_screen-- > 0 && s.rem > 1) xcb_screen_next(&s);
    uint32_t list = name_of(x, "_NET_CLIENT_LIST"), pid = name_of(x, "_NET_WM_PID"), state = name_of(x, "_NET_WM_STATE");
    uint32_t tall = name_of(x, "_NET_WM_STATE_MAXIMIZED_VERT"), wide = name_of(x, "_NET_WM_STATE_MAXIMIZED_HORZ");
    xcb_get_property_reply_t *all = xcb_get_property_reply(x, xcb_get_property(x, 0, s.data->root, list, XCB_ATOM_WINDOW, 0, 4096), NULL);
    for (int i = 0; all && all->format == 32 && i < xcb_get_property_value_length(all) / 4; i++) {
        xcb_window_t w = ((xcb_window_t *)xcb_get_property_value(all))[i];
        if (!holds(x, w, pid, (uint32_t)getpid())) continue;
        if (on && !holds(x, w, state, tall) && !holds(x, w, state, wide)) continue;
        still = on != 0;
        xcb_client_message_event_t m = { .response_type = XCB_CLIENT_MESSAGE, .format = 32, .window = w, .type = state };
        m.data.data32[0] = !on;
        m.data.data32[1] = tall;
        m.data.data32[2] = wide;
        m.data.data32[3] = 1;
        xcb_send_event(x, 0, s.data->root, XCB_EVENT_MASK_SUBSTRUCTURE_REDIRECT | XCB_EVENT_MASK_SUBSTRUCTURE_NOTIFY, (const char *)&m);
    }
    free(all);
    xcb_flush(x);
    xcb_disconnect(x);
    if (!on) { was = false; return 1; }
    if (still) { was = true; if (asked++ < 8) return 0; }
    asked = 0;
    return 1;
}
int32_t tv_carry(int32_t step) { (void)step; return 0; } // the title bar moves it

// mpv shows every picture format that channels come in.
void tv_pointer(int32_t on) { (void)on; } // the window code offers no way
int32_t tv_plays(int32_t kind) { (void)kind; return 1; }

void tv_browse(const uint8_t *url, size_t n) {
    char to[512];
    if (n >= sizeof(to)) return;
    memcpy(to, url, n);
    to[n] = 0;
    pid_t p = fork();
    if (p == 0) {
        // Twice, so that nobody has to wait for the browser to end.
        if (fork() == 0) { execlp("xdg-open", "xdg-open", to, (char *)NULL); _exit(127); }
        _exit(0);
    }
    if (p > 0) waitpid(p, NULL, 0);
}

// This computer's time zone at a moment, in seconds ahead of UTC.
int32_t tv_zone(double at) {
    time_t t = (time_t)at;
    struct tm here;
    return localtime_r(&t, &here) ? (int32_t)here.tm_gmtoff : 0;
}
