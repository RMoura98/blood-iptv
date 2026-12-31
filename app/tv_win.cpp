// The video half of the Windows app. Windows' own player draws into a layer of the window that
// sits under Blood's transparent interface layer, so controls can float over the picture.
// Every function here is called on the main thread; only Ears is called from the player's own.
#ifndef UNICODE
#define UNICODE
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <commctrl.h>
#include <mmsystem.h>
#include <avrt.h>
#include <shellapi.h>
#include <shlobj.h>
#include <dwmapi.h>
#include <d3d11.h>
#include <d3d10.h>
#include <dcomp.h>
#include <d3dcompiler.h>
#include <dxgi1_3.h>
#include <mfapi.h>
#include <mfmediaengine.h>
#include <mftransform.h>
#include <oleauto.h>
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

struct TvState {
    double pos, start, end; // seconds, on the stream's own clock
    double idle;            // seconds since the mouse last moved
    double date;            // the player doesn't say, so the app works it out
    int32_t playing, waiting, failed, ready, visible, wide, high;
    double shown, missed;   // frames
    double rate, ahead;     // the stream's frames a second, and seconds of video in hand
    int32_t laced;          // sent as half pictures
    double early, late;     // pictures shown far too soon or too late after the one before
    int32_t split;          // 0: whole pictures, 1: looking for halves, 2: showing halves, -1: can't
    double torn;            // torn spots in a million, the most lately
};

// Listens to one player. The player may still be talking after it has been replaced.
class Ears final : public IMFMediaEngineNotify {
    volatile LONG refs = 1;
public:
    volatile LONG first = 0, waiting = 0;
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID id, void **out) override {
        if (id == __uuidof(IUnknown) || id == __uuidof(IMFMediaEngineNotify)) { *out = this; AddRef(); return S_OK; }
        *out = nullptr;
        return E_NOINTERFACE;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return (ULONG)InterlockedIncrement(&refs); }
    ULONG STDMETHODCALLTYPE Release() override {
        LONG n = InterlockedDecrement(&refs);
        if (n == 0) delete this;
        return (ULONG)n;
    }
    HRESULT STDMETHODCALLTYPE EventNotify(DWORD event, DWORD_PTR, DWORD) override {
        if (event == MF_MEDIA_ENGINE_EVENT_FIRSTFRAMEREADY) InterlockedExchange(&first, 1);
        if (event == MF_MEDIA_ENGINE_EVENT_WAITING) InterlockedExchange(&waiting, 1);
        if (event == MF_MEDIA_ENGINE_EVENT_PLAYING) InterlockedExchange(&waiting, 0);
        return S_OK;
    }
};

template <class T> static void drop(T *&p) { if (p) { p->Release(); p = nullptr; } }

static HWND window;
static ID3D11Device *gpu;
static IMFDXGIDeviceManager *manager;
static IMFMediaEngineClassFactory *factory;
static IDCompositionDevice *comp;
static IDCompositionTarget *target;
static IDCompositionVisual *root, *base, *panel, *back, *screen;
static IDCompositionRectangleClip *edge; // rounds the panel's corners
static IDXGISwapChain1 *black, *around;
static IMFMediaEngine *engine;
static IMFMediaEngineEx *engine_ex;
static Ears *ears;
static double in_l, in_t, in_r, in_b, round_by;
static int32_t frame_rgb;
static RECT placed;
static bool muted, told, broken, awake;
static POINT mouse;
static ULONGLONG moved;
static double aim; // where to jump once the last jump is over and the bar has stopped moving
static ULONGLONG aimed;
static bool aiming;

static bool ok(HRESULT hr, const char *what) {
    if (SUCCEEDED(hr)) return true;
    fprintf(stderr, "video: %s failed, %08lx\n", what, (unsigned long)hr);
    fflush(stderr);
    return false;
}

// What the computer may do while nothing plays: sleep, unless something is to be recorded.
static EXECUTION_STATE rest(void) { return awake ? ES_CONTINUOUS | ES_SYSTEM_REQUIRED : ES_CONTINUOUS; }

static double scale(void) { UINT d = GetDpiForWindow(window); return d ? d / 96.0 : 1.0; }

static bool unseen; // the mouse pointer is hidden

// The small window that stays on top. It has no title bar: it is moved by its picture, and
// resized by its edges, where it keeps the shape of a TV picture.
static bool small_on;
static WINDOWPLACEMENT usual;
static LONG_PTR usual_style;
static RECT corner; // where the small one was last
static POINT held_at, held_from;
static bool held, carried;

static LRESULT edge_at(HWND h, LPARAM l) {
    RECT r;
    GetWindowRect(h, &r);
    int x = (short)LOWORD(l), y = (short)HIWORD(l), by = (int)(7 * scale());
    int across = x < r.left + by ? 0 : x >= r.right - by ? 2 : 1, down = y < r.top + by ? 0 : y >= r.bottom - by ? 2 : 1;
    static const LRESULT names[3][3] = { { HTTOPLEFT, HTTOP, HTTOPRIGHT }, { HTLEFT, HTCLIENT, HTRIGHT }, { HTBOTTOMLEFT, HTBOTTOM, HTBOTTOMRIGHT } };
    return names[down][across];
}

static LRESULT CALLBACK smallest(HWND h, UINT msg, WPARAM w, LPARAM l, UINT_PTR, DWORD_PTR) {
    if (unseen && (msg == WM_SETCURSOR || msg == WM_MOUSEMOVE)) {
        POINT p;
        if (GetCursorPos(&p) && p.x == mouse.x && p.y == mouse.y) { if (msg == WM_SETCURSOR) { SetCursor(nullptr); return TRUE; } }
        else unseen = false;
    }
    if (small_on) {
        if (msg == WM_NCCALCSIZE && w) return 0;
        if (msg == WM_NCHITTEST) return edge_at(h, l);
        if (msg == WM_NCACTIVATE) l = -1; // or Windows paints a title bar over the picture
        // Neither may fill the screen: a double click on the edge, and F11.
        if (msg == WM_NCLBUTTONDBLCLK || (msg == WM_KEYDOWN && w == VK_F11)) return 0;
        if (msg == WM_SIZING && l) {
            RECT *z = (RECT *)l;
            if (w == WMSZ_TOP || w == WMSZ_BOTTOM) z->right = z->left + (z->bottom - z->top) * 16 / 9;
            else if (w == WMSZ_TOPLEFT || w == WMSZ_TOPRIGHT) z->top = z->bottom - (z->right - z->left) * 9 / 16;
            else z->bottom = z->top + (z->right - z->left) * 9 / 16;
            return TRUE;
        }
    }
    LRESULT r = DefSubclassProc(h, msg, w, l);
    if (msg == WM_GETMINMAXINFO && l) {
        MINMAXINFO *m = (MINMAXINFO *)l;
        LONG x = (LONG)((small_on ? 320 : 860) * scale()), y = (LONG)((small_on ? 180 : 540) * scale());
        if (m->ptMinTrackSize.x < x) m->ptMinTrackSize.x = x;
        if (m->ptMinTrackSize.y < y) m->ptMinTrackSize.y = y;
    }
    return r;
}

static BOOL CALLBACK pick(HWND h, LPARAM out) {
    RECT r;
    if (!IsWindowVisible(h) || GetWindow(h, GW_OWNER) || !GetClientRect(h, &r) || r.right < 200 || r.bottom < 200) return TRUE;
    *(HWND *)out = h;
    return FALSE;
}

// A sheet of one colour: black behind the picture, and the window's own colour around it.
static bool make_sheet(int32_t rgb, IDXGISwapChain1 **out) {
    IDXGIDevice *dx = nullptr;
    IDXGIAdapter *card = nullptr;
    IDXGIFactory2 *maker = nullptr;
    DXGI_SWAP_CHAIN_DESC1 d = {};
    d.Width = d.Height = 16;
    d.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
    d.SampleDesc.Count = 1;
    d.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    d.BufferCount = 2;
    d.Scaling = DXGI_SCALING_STRETCH;
    d.SwapEffect = DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL;
    d.AlphaMode = DXGI_ALPHA_MODE_IGNORE;
    bool good = ok(gpu->QueryInterface(__uuidof(IDXGIDevice), (void **)&dx), "graphics device") && ok(dx->GetAdapter(&card), "graphics card") &&
                ok(card->GetParent(__uuidof(IDXGIFactory2), (void **)&maker), "graphics factory") && ok(maker->CreateSwapChainForComposition(gpu, &d, nullptr, out), "backdrop");
    if (good) {
        ID3D11Texture2D *t = nullptr;
        ID3D11RenderTargetView *v = nullptr;
        ID3D11DeviceContext *c = nullptr;
        gpu->GetImmediateContext(&c);
        if (SUCCEEDED((*out)->GetBuffer(0, __uuidof(ID3D11Texture2D), (void **)&t)) && SUCCEEDED(gpu->CreateRenderTargetView(t, nullptr, &v))) {
            const float none[4] = { (rgb >> 16 & 255) / 255.0f, (rgb >> 8 & 255) / 255.0f, (rgb & 255) / 255.0f, 1 };
            c->ClearRenderTargetView(v, none);
        }
        (*out)->Present(0, 0);
        drop(v); drop(t); drop(c);
    }
    drop(maker); drop(card); drop(dx);
    return good;
}

static bool drawn_slowly; // no graphics chip: the processor does its work
static bool no_chip(void) {
    IDXGIDevice *dx = nullptr;
    IDXGIAdapter *card = nullptr;
    DXGI_ADAPTER_DESC d = {};
    bool none = SUCCEEDED(gpu->QueryInterface(__uuidof(IDXGIDevice), (void **)&dx)) && SUCCEEDED(dx->GetAdapter(&card)) && SUCCEEDED(card->GetDesc(&d)) &&
                d.VendorId == 0x1414 && d.DeviceId == 0x8c; // Microsoft's own drawing in software
    drop(card); drop(dx);
    return none;
}

static bool make_player_parts(void) {
    HRESULT co = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    if (FAILED(co) && co != RPC_E_CHANGED_MODE && !ok(co, "COM")) return false;
    if (!ok(MFStartup(MF_VERSION, MFSTARTUP_FULL), "Media Foundation")) return false;
    UINT flags = D3D11_CREATE_DEVICE_BGRA_SUPPORT;
    HRESULT hr = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, flags | D3D11_CREATE_DEVICE_VIDEO_SUPPORT, nullptr, 0, D3D11_SDK_VERSION, &gpu, nullptr, nullptr);
    if (FAILED(hr)) hr = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, flags, nullptr, 0, D3D11_SDK_VERSION, &gpu, nullptr, nullptr);
    if (FAILED(hr)) hr = D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, flags, nullptr, 0, D3D11_SDK_VERSION, &gpu, nullptr, nullptr);
    if (!ok(hr, "graphics")) return false;
    drawn_slowly = no_chip();
    ID3D10Multithread *many = nullptr;
    if (SUCCEEDED(gpu->QueryInterface(__uuidof(ID3D10Multithread), (void **)&many))) { many->SetMultithreadProtected(TRUE); many->Release(); }
    UINT token = 0;
    if (!ok(MFCreateDXGIDeviceManager(&token, &manager), "device manager") || !ok(manager->ResetDevice(gpu, token), "device manager")) return false;
    if (!ok(CoCreateInstance(CLSID_MFMediaEngineClassFactory, nullptr, CLSCTX_INPROC_SERVER, __uuidof(IMFMediaEngineClassFactory), (void **)&factory), "player factory")) return false;
    IDXGIDevice *dx = nullptr;
    gpu->QueryInterface(__uuidof(IDXGIDevice), (void **)&dx);
    hr = DCompositionCreateDevice(dx, __uuidof(IDCompositionDevice), (void **)&comp);
    drop(dx);
    // `FALSE`: under the interface, which Blood draws in the window's top layer.
    if (!ok(hr, "layers") || !ok(comp->CreateTargetForHwnd(window, FALSE, &target), "video layer")) return false;
    if (!ok(comp->CreateVisual(&root), "layer") || !ok(comp->CreateVisual(&back), "layer") || !ok(comp->CreateVisual(&base), "layer") ||
        !ok(comp->CreateVisual(&panel), "layer") || !ok(comp->CreateRectangleClip(&edge), "corners") || !make_sheet(0, &black)) return false;
    back->SetContent(black);
    back->SetBitmapInterpolationMode(DCOMPOSITION_BITMAP_INTERPOLATION_MODE_NEAREST_NEIGHBOR);
    base->SetBitmapInterpolationMode(DCOMPOSITION_BITMAP_INTERPOLATION_MODE_NEAREST_NEIGHBOR);
    // Larger than any screen, so it never has to follow the window's size.
    D2D_MATRIX_3X2_F huge = {};
    huge._11 = huge._22 = 1000;
    base->SetTransform(huge);
    panel->SetClip(edge);
    panel->AddVisual(back, FALSE, nullptr);
    root->AddVisual(base, FALSE, nullptr);
    target->SetRoot(root);
    comp->Commit();
    return true;
}

// Shows the pictures. Windows' player can put them on the screen itself, but does so by a coarse
// clock: each lands a little early or late, which looks choppy though none is skipped. So a thread of
// our own takes each picture as it comes due and shows it at an even pace, in step with the screen.
struct Slide { ID3D11Texture2D *sheet; ID3D11RenderTargetView *v; double due; };
struct Show {
    IMFMediaEngineEx *of;
    IDXGISwapChain1 *pane;              // none when Windows' player shows the pictures itself
    HANDLE thread;
    volatile LONG stop, wide, high;     // the size wanted
    volatile LONG step;                 // microseconds from one picture to the next, as the stream says
    volatile LONG apart;                // the same, from the pictures themselves, for streams that don't say
    volatile LONG halves, lower;        // sent as two halves, and whether the lower one comes first
    volatile LONG split, torn;          // how that goes, and torn spots in a million
    volatile LONG shown, lost, early, late;
};
static Show *show;
static volatile LONG fielded;           // the app knows from the stream itself that it comes in halves
// For finding out what makes playback uneven: milliseconds between one picture and the next.
static float gaps[8192];
static volatile LONG gap_count;
// 0: our own thread shows the pictures. 1: Windows' player does. 2: the same, with a finer clock.
static int way;
static bool patient; // keep splitting pictures even when it is too slow, for tests
static volatile LONG cleaning; // how much to clean and sharpen: 0 off, 1 low, 2 high

static double clock_ms(void) {
    static LARGE_INTEGER f;
    LARGE_INTEGER t;
    if (!f.QuadPart) QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&t);
    return t.QuadPart * 1000.0 / f.QuadPart;
}

static void nap(HANDLE clock, double ms) {
    LARGE_INTEGER wait;
    wait.QuadPart = -(LONGLONG)(ms * 10000);
    if (clock && SetWaitableTimer(clock, &wait, 0, nullptr, nullptr, FALSE)) WaitForSingleObject(clock, 100); else Sleep(1);
}

// The screen the window is on, to keep in step with it.
static IDXGIOutput *screen_of(HMONITOR on) {
    IDXGIFactory1 *f = nullptr;
    IDXGIOutput *found = nullptr;
    if (FAILED(CreateDXGIFactory1(__uuidof(IDXGIFactory1), (void **)&f))) return nullptr;
    IDXGIAdapter *card = nullptr;
    for (UINT i = 0; !found && SUCCEEDED(f->EnumAdapters(i, &card)); i++) {
        IDXGIOutput *o = nullptr;
        for (UINT k = 0; !found && SUCCEEDED(card->EnumOutputs(k, &o)); k++) {
            DXGI_OUTPUT_DESC d;
            if (SUCCEEDED(o->GetDesc(&d)) && d.Monitor == on) found = o; else o->Release();
        }
        card->Release();
    }
    f->Release();
    return found;
}

// `apart` is how far apart the pictures should be.
static void shown_one(Show *me, double at, double apart, double &before) {
    if (before && apart > 0 && apart < 500) {
        double gap = at - before;
        gaps[(gap_count & 8191)] = (float)gap;
        InterlockedIncrement(&gap_count);
        // Half a picture off, but never less than a screen at 60 Hz can help: it shows 50 a second
        // by keeping every fifth one for two beats.
        double slack = fmax(15, apart / 2);
        if (gap < apart - slack) InterlockedIncrement(&me->early);
        if (gap > apart + slack) InterlockedIncrement(&me->late);
    }
    before = at;
}

// TV often sends a picture as two halves, its odd and its even lines, taken a moment apart. Shown
// together they tear moving edges into fine lines. So each half becomes a picture of its own.
static const char *const recipes = R"(
Texture2D<float4> now : register(t0);
Texture2D<float4> then : register(t1);
cbuffer Which : register(b0) { int half_; int3 unused; };
float4 corner(uint i : SV_VertexID) : SV_Position { return float4(i == 1 ? 3 : -1, i == 2 ? -3 : 1, 0, 1); }
float lum(Texture2D<float4> t, int2 p) { return dot(t.Load(int3(p, 0)).rgb, float3(.3, .6, .1)); }
// The colour without its brightness. The two halves of a picture keep colour in turns of two lines.
float3 hue(float3 c) { uint w, h; now.GetDimensions(w, h); return c - dot(c, h < 720 ? float3(.299, .587, .114) : float3(.2126, .7152, .0722)); }
float3 tint(Texture2D<float4> t, int2 p) { return hue(t.Load(int3(p, 0)).rgb); }
bool stripes(float3 c, float3 u, float3 d, float least) { float3 a = c - u, b = c - d, e = u - d; return dot(a, b) > least * least && dot(e, e) * 4 < dot(a, b); }
// Keeps only spots that look like two halves of different moments, for counting them.
float4 torn(float4 at : SV_Position) : SV_Target {
    int2 p = int2(at.xy) * 4 + int2(1, 3);
    float a = lum(now, p - int2(0, 2)), b = lum(now, p - int2(0, 1)), c = lum(now, p), d = lum(now, p + int2(0, 1)), e = lum(now, p + int2(0, 2));
    float gap = min(abs(c - b), abs(c - d));
    bool light = gap >= .05 && (c - b) * (c - d) > 0 && max(max(abs(a - c), abs(e - c)), abs(b - d)) <= gap * .5;
    if (light && max(abs(c - lum(then, p)), abs(b - lum(then, p - int2(0, 1)))) > .03) return 1;
    // Some graphics chips smooth the brightness and leave the colour torn.
    float3 q = tint(now, p), up = tint(now, p - int2(0, 2)), down = tint(now, p + int2(0, 2)), far = tint(now, p + int2(0, 4)) - q;
    if (!stripes(q, up, down, .04) || dot(far, far) * 4 > dot(q - up, q - up)) discard;
    return 1;
}
// One half as a whole picture: its own lines, and the others too wherever nothing moved.
// Thin still lines, such as those of captions, must not be taken for torn edges, or they blink with
// every half. A torn edge goes on for several lines, and has changed about as much as it is torn.
float4 lines(int2 p) {
    float4 own = now.Load(int3(p, 0));
    if ((p.y & 1) == half_) return own;
    uint w, h; now.GetDimensions(w, h);
    int up = p.y > 0 ? -1 : 1, down = p.y + 1 < (int)h ? 1 : -1;
    float tear = 0, moved = 0;
    float c0 = lum(now, p), u0 = lum(now, p + int2(0, up)), d0 = lum(now, p + int2(0, down));
    [branch] if (abs(c0 - u0) + abs(c0 - d0) < .012) return own; // plain ground, which is most of it
    for (int x = -1; x <= 1; x++) {
        float c = lum(now, p + int2(x, 0)), u = lum(now, p + int2(x, up)), d = lum(now, p + int2(x, down));
        float q = (c - u) * (c - d) > 0 ? min(abs(c - u), abs(c - d)) : 0;
        if (min(abs(c - lum(now, p + int2(x, 2 * up))), abs(c - lum(now, p + int2(x, 2 * down)))) <= q * .5) tear = max(tear, q);
        moved = max(moved, max(abs(c - lum(then, p + int2(x, 0))), max(abs(u - lum(then, p + int2(x, up))), abs(d - lum(then, p + int2(x, down))))));
    }
    if (tear < .015 || moved < .02) return own;
    // Fill in along the edge that fits best.
    int best = 0;
    float least = 1e9, straight = 0;
    for (int k = -2; k <= 2; k++) {
        float off = abs(k) * .01;
        for (int j = -1; j <= 1; j++) off += abs(lum(now, p + int2(k + j, up)) - lum(now, p + int2(j - k, down)));
        if (k == 0) straight = off;
        if (off < least) { least = off; best = k; }
    }
    float4 fill = (now.Load(int3(p + int2(best, up), 0)) + now.Load(int3(p + int2(-best, down), 0))) * .5;
    // Straight up and down, two more lines of the same half make it sharper.
    if (straight <= least * 1.3 + .03) {
        float4 a = now.Load(int3(p + int2(0, up), 0)), b = now.Load(int3(p + int2(0, down), 0)), room = abs(a - b) * .5 + .02;
        int far_up = p.y >= 3 ? -3 : up, far_down = p.y + 3 < (int)h ? 3 : down;
        fill = clamp((9 * (a + b) - now.Load(int3(p + int2(0, far_up), 0)) - now.Load(int3(p + int2(0, far_down), 0))) / 16, min(a, b) - room, max(a, b) + room);
    }
    // No further than it was torn, and little by little, so that noise can't switch it on and off.
    float far = abs(dot(fill.rgb - own.rgb, float3(.3, .6, .1)));
    return lerp(own, fill, min(1, 1.2 * tear / max(far, .000001)) * saturate((moved / max(tear, .02) - .25) / .35));
}
float4 whole(float4 at : SV_Position) : SV_Target {
    int2 p = int2(at.xy);
    float4 full = lines(p);
    float3 own = tint(now, p);
    if (((p.y >> 1) & 1) != half_) {
        float3 u = tint(now, p - int2(0, 2)), d = tint(now, p + int2(0, 2));
        float3 a = own - tint(then, p), b = u - tint(then, p - int2(0, 2)), c = d - tint(then, p + int2(0, 2));
        float3 e = own - tint(now, p - int2(0, 4)), f = own - tint(now, p + int2(0, 4));
        float gap = dot(own - u, own - d);
        if (max(dot(a, a), max(dot(b, b), dot(c, c))) > max(.0002, gap * .04) && stripes(own, u, d, .012) && min(dot(e, e), dot(f, f)) <= gap * .25) own = (u + d) * .5;
    }
    return float4(full.rgb - hue(full.rgb) + own, 1);
}
cbuffer Size : register(b1) { float2 size; float clean_, crisp_; };
// Low bitrates leave faint steps, where the squares a picture is sent in meet, and specks around edges.
// This evens out what differs only a little and leaves real edges alone. Nothing here switches on or
// off at a point: whatever is nearly the same in both halves of a picture has to stay so.
float4 tidy(float4 at : SV_Position) : SV_Target {
    static const int2 around_[12] = { int2(1, 0), int2(-1, 0), int2(0, 1), int2(0, -1), int2(1, 1), int2(-1, 1), int2(1, -1), int2(-1, -1), int2(2, 0), int2(-2, 0), int2(0, 2), int2(0, -2) };
    uint w, h; now.GetDimensions(w, h);
    int2 p = int2(at.xy), last = int2(w - 1, h - 1);
    float3 own = now.Load(int3(p, 0)).rgb, sum = own;
    float all = 1;
    for (int i = 0; i < 12; i++) {
        int2 q = clamp(p + around_[i], 0, last);
        float3 c = now.Load(int3(q, 0)).rgb;
        float far = dot(abs(c - own), float3(.3, .6, .1)) / (any((p ^ q) & ~7) ? clean_ * 1.7 : clean_);
        float k = saturate(1 - far * far) * (i < 4 ? .8 : i < 8 ? .6 : .4);
        sum += k * c;
        all += k;
    }
    return float4(sum / all, 1);
}
// Makes edges steeper once the specks are gone. Faint differences are left as they are, and an edge
// never goes far past the colours next to it, which would draw a bright line around it.
// Strong edges are sharp already. They are left alone, or captions wobble more.
float4 crisp(float4 at : SV_Position) : SV_Target {
    uint w, h; now.GetDimensions(w, h);
    int2 p = int2(at.xy), last = int2(w - 1, h - 1);
    float3 own = now.Load(int3(p, 0)).rgb;
    float c = dot(own, float3(.3, .6, .1)), least = c, most = c, sum = 4 * c;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        if (x == 0 && y == 0) continue;
        float n = lum(now, clamp(p + int2(x, y), 0, last));
        least = min(least, n); most = max(most, n);
        sum += n * (x == 0 || y == 0 ? 2 : 1);
    }
    float d = c - sum / 16, a = abs(d);
    float to = clamp(c + d * crisp_ * a / (a + .004) * saturate(1.2 - 4 * (most - least)), least - .02, most + .02);
    return float4(saturate(own + to - c), 1);
}
// Brings the picture to the size it is shown at, first across, then down. Every pixel takes in all
// the detail it covers. Simple stretching skips some of it, which looks soft and makes thin lines crawl.
float3 fit(float2 at, bool across) {
    uint w, h; now.GetDimensions(w, h);
    int most = (across ? w : h) - 1;
    float step = (most + 1) / (across ? size.x : size.y), middle = (across ? at.x : at.y) * step - .5, wide = max(1, step * .85);
    if (step == 1) {
        // Nothing to stretch. Make edges a little steeper instead, without going past what is next to them.
        float3 c = now.Load(int3(at, 0)).rgb;
        int2 side = across ? int2(1, 0) : int2(0, 1), last = int2(w - 1, h - 1);
        float3 a = now.Load(int3(clamp(int2(at) - side, 0, last), 0)).rgb, b = now.Load(int3(clamp(int2(at) + side, 0, last), 0)).rgb;
        return clamp(c + .35 * (2 * c - a - b), min(c, min(a, b)), max(c, max(a, b)));
    }
    int from = (int)ceil(middle - 2 * wide), to = (int)floor(middle + 2 * wide);
    float3 sum = 0;
    float all = 0;
    [loop] for (int i = from; i <= to; i++) {
        float x = abs(i - middle) / wide;
        float k = x < 1 ? (1.1 * x - 2.1) * x * x + 1 : x < 2 ? -.9 * (((x - 5) * x + 8) * x - 4) : 0;
        int n = clamp(i, 0, most);
        sum += k * now.Load(across ? int3(n, at.y, 0) : int3(at.x, n, 0)).rgb;
        all += k;
    }
    return sum / all;
}
float4 across(float4 at : SV_Position) : SV_Target { return float4(fit(at.xy, true), 1); }
float4 along(float4 at : SV_Position) : SV_Target { return float4(fit(at.xy, false), 1); }
)";

struct Sheet { ID3D11Texture2D *t; ID3D11RenderTargetView *v; ID3D11ShaderResourceView *r; };
static void drop(Sheet &s) { drop(s.r); drop(s.v); drop(s.t); }
static bool make(Sheet &s, UINT x, UINT y) {
    D3D11_TEXTURE2D_DESC d = {};
    d.Width = x; d.Height = y; d.MipLevels = d.ArraySize = 1; d.Format = DXGI_FORMAT_B8G8R8A8_UNORM; d.SampleDesc.Count = 1;
    d.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
    return SUCCEEDED(gpu->CreateTexture2D(&d, nullptr, &s.t)) && SUCCEEDED(gpu->CreateRenderTargetView(s.t, nullptr, &s.v)) && SUCCEEDED(gpu->CreateShaderResourceView(s.t, nullptr, &s.r));
}

// Splits pictures into their halves on the graphics chip, and cleans them up.
struct Splitter {
    ID3D11VertexShader *all;
    ID3D11PixelShader *torn, *whole, *across, *along, *tidy, *crisp;
    ID3D11Buffer *which, *size;
    ID3D11Query *count;
    ID3D10Multithread *lock;
    Sheet now, then, half, spots, mid, even, sharp;
    UINT wide, high, mid_wide, mid_high;
    bool counting, fresh, cleans;
};

static ID3DBlob *cook(const char *name, const char *kind) {
    ID3DBlob *out = nullptr, *why = nullptr;
    HRESULT hr = D3DCompile(recipes, strlen(recipes), nullptr, nullptr, nullptr, name, kind, D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &out, &why);
    if (FAILED(hr)) { fprintf(stderr, "video: %s: %s\n", name, why ? (const char *)why->GetBufferPointer() : "?"); fflush(stderr); }
    drop(why);
    return out;
}

static void end_split(Splitter &s) {
    drop(s.all); drop(s.torn); drop(s.whole); drop(s.across); drop(s.along); drop(s.tidy); drop(s.crisp); drop(s.mid); drop(s.even); drop(s.sharp); drop(s.which); drop(s.size); drop(s.count); drop(s.lock);
    drop(s.now); drop(s.then); drop(s.half); drop(s.spots);
}

static bool start_split(Splitter &s) {
    ID3DBlob *a = cook("corner", "vs_4_0"), *b = cook("torn", "ps_4_0"), *c = cook("whole", "ps_4_0"), *d = cook("across", "ps_4_0"), *e = cook("along", "ps_4_0");
    D3D11_BUFFER_DESC bd = {};
    bd.ByteWidth = 16;
    bd.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
    D3D11_QUERY_DESC qd = { D3D11_QUERY_OCCLUSION, 0 };
    bool good = a && b && c && d && e && SUCCEEDED(gpu->CreateVertexShader(a->GetBufferPointer(), a->GetBufferSize(), nullptr, &s.all)) &&
                SUCCEEDED(gpu->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &s.torn)) &&
                SUCCEEDED(gpu->CreatePixelShader(c->GetBufferPointer(), c->GetBufferSize(), nullptr, &s.whole)) &&
                SUCCEEDED(gpu->CreatePixelShader(d->GetBufferPointer(), d->GetBufferSize(), nullptr, &s.across)) &&
                SUCCEEDED(gpu->CreatePixelShader(e->GetBufferPointer(), e->GetBufferSize(), nullptr, &s.along)) &&
                SUCCEEDED(gpu->CreateBuffer(&bd, nullptr, &s.which)) && SUCCEEDED(gpu->CreateBuffer(&bd, nullptr, &s.size)) && SUCCEEDED(gpu->CreateQuery(&qd, &s.count)) &&
                SUCCEEDED(gpu->QueryInterface(__uuidof(ID3D10Multithread), (void **)&s.lock));
    drop(a); drop(b); drop(c); drop(d); drop(e);
    // The picture can do without these two.
    ID3DBlob *f = cook("tidy", "ps_4_0"), *g = cook("crisp", "ps_4_0");
    s.cleans = good && f && g && SUCCEEDED(gpu->CreatePixelShader(f->GetBufferPointer(), f->GetBufferSize(), nullptr, &s.tidy)) &&
               SUCCEEDED(gpu->CreatePixelShader(g->GetBufferPointer(), g->GetBufferSize(), nullptr, &s.crisp));
    drop(f); drop(g);
    return good;
}

static void draw(ID3D11DeviceContext *c, Splitter &s, ID3D11PixelShader *how, ID3D11RenderTargetView *to, UINT x, UINT y, ID3D11ShaderResourceView *from, ID3D11ShaderResourceView *before) {
    ID3D11ShaderResourceView *in[2] = { from, before }, *none[2] = {};
    ID3D11Buffer *facts[2] = { s.which, s.size };
    D3D11_VIEWPORT v = { 0, 0, (float)x, (float)y, 0, 1 };
    c->ClearState();
    c->OMSetRenderTargets(1, &to, nullptr);
    c->RSSetViewports(1, &v);
    c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    c->VSSetShader(s.all, nullptr, 0);
    c->PSSetShader(how, nullptr, 0);
    c->PSSetShaderResources(0, 2, in);
    c->PSSetConstantBuffers(0, 2, facts);
    c->Draw(3, 0);
    c->PSSetShaderResources(0, 2, none);
}

// Takes the due picture in its own size. False when it can't.
static bool take(IMFMediaEngineEx *of, ID3D11DeviceContext *c, Splitter &s, UINT x, UINT y) {
    if (x != s.wide || y != s.high) {
        drop(s.now); drop(s.then); drop(s.half); drop(s.spots); drop(s.even); drop(s.sharp);
        s.wide = s.high = 0;
        if (!make(s.now, x, y) || !make(s.then, x, y) || !make(s.half, x, y) || !make(s.spots, x / 4, y / 4)) return false;
        s.wide = x; s.high = y; s.fresh = true;
    }
    Sheet old = s.then;
    s.then = s.now;
    s.now = old;
    RECT all = { 0, 0, (LONG)x, (LONG)y };
    MFARGB none = { 0, 0, 0, 255 };
    if (FAILED(of->TransferVideoFrame(s.now.t, nullptr, &all, &none))) return false;
    if (s.fresh) { c->CopyResource(s.then.t, s.now.t); s.fresh = false; }
    return true;
}

// Counts torn spots, a few pictures behind so that nothing has to wait. -1 while it isn't known.
static double tears(ID3D11DeviceContext *c, Splitter &s) {
    double part = -1;
    if (s.counting) {
        UINT64 n = 0;
        if (c->GetData(s.count, &n, sizeof n, D3D11_ASYNC_GETDATA_DONOTFLUSH) != S_OK) return part;
        part = (double)n / ((s.wide / 4) * (s.high / 4));
    }
    c->Begin(s.count);
    draw(c, s, s.torn, s.spots.v, s.wide / 4, s.high / 4, s.now.r, s.then.r);
    c->End(s.count);
    s.counting = true;
    return part;
}

// Draws the picture, or one half of it (0 upper, 1 lower), at the size it is shown. `clean` is how much to clean it up.
static void render(ID3D11DeviceContext *c, Splitter &s, ID3D11RenderTargetView *to, LONG x, LONG y, int half, LONG clean) {
    int which[4] = { half, 0, 0, 0 };
    // What still counts as a speck, and how much steeper edges get. Tried on 1080i at 3 Mbit/s.
    float size[4] = { (float)x, (float)y, clean > 1 ? .035f : .02f, clean > 1 ? 1.6f : .8f };
    c->UpdateSubresource(s.which, 0, nullptr, which, 0, 0);
    c->UpdateSubresource(s.size, 0, nullptr, size, 0, 0);
    if (half >= 0) draw(c, s, s.whole, s.half.v, s.wide, s.high, s.now.r, s.then.r);
    ID3D11ShaderResourceView *from = half >= 0 ? s.half.r : s.now.r;
    if (clean > 0 && s.cleans && !s.sharp.r) s.cleans = make(s.even, s.wide, s.high) && make(s.sharp, s.wide, s.high);
    if (clean > 0 && s.cleans) {
        draw(c, s, s.tidy, s.even.v, s.wide, s.high, from, nullptr);
        draw(c, s, s.crisp, s.sharp.v, s.wide, s.high, s.even.r, nullptr);
        from = s.sharp.r;
    }
    if (s.mid_wide != (UINT)x || s.mid_high != s.high) {
        drop(s.mid);
        s.mid_wide = s.mid_high = 0;
        if (!make(s.mid, x, s.high)) return;
        s.mid_wide = x; s.mid_high = s.high;
    }
    draw(c, s, s.across, s.mid.v, x, s.high, from, nullptr);
    draw(c, s, s.along, to, x, y, s.mid.r, nullptr);
}

// Whether this computer keeps up with splitting. One bad moment says nothing: another program can
// take the processor for a second. So only a row of bad stretches counts, and it's tried again later.
static double tired_for = 60000; // ms, twice as long each time
struct Pace {
    double from = 0, seen = 0, until = 0, rest = tired_for;
    LONG lost = 0;
    int bad = 0;
    bool upset = false;
    bool resting(double t) const { return t < until; }
    // Called with every picture while splitting. False when it's time to stop.
    bool fine(double t, LONG lost_now) {
        if (seen && t - seen > 250) upset = true; // a wait, a pause or a jump
        seen = t;
        if (!from) { from = t; lost = lost_now; upset = true; return true; } // the first seconds don't count
        if (t - from < 3000) return true;
        LONG gone = lost_now - lost;
        if (upset) {} else if (gone > 60) bad += 2; else if (gone > 15) bad++; else bad = 0;
        from = t; lost = lost_now; upset = false;
        if (bad < 4) return true;
        until = t + rest;
        rest = fmin(rest * 2, 960000);
        from = seen = 0; bad = 0;
        return false;
    }
};

static DWORD WINAPI show_pictures(void *p) {
    Show *me = (Show *)p;
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_HIGHEST);
    // Windows keeps time for threads that say they play video, also while a game or a build takes the rest.
    DWORD task = 0;
    HANDLE lane = AvSetMmThreadCharacteristicsW(L"Playback", &task);
    if (lane) AvSetMmThreadPriority(lane, AVRT_PRIORITY_HIGH);
    HANDLE clock = CreateWaitableTimerExW(nullptr, nullptr, 0x2 /* high resolution */, TIMER_ALL_ACCESS);
    ID3D11DeviceContext *c = nullptr;
    gpu->GetImmediateContext(&c);
    IDXGIOutput *glass = nullptr;
    HMONITOR on = nullptr;
    const int ROOM = 6;
    Slide line[ROOM] = {}; // pictures waiting for their turn, oldest first
    int n = 0;
    double off = 0, beat = 1000.0 / 60, before = 0, last = 0, looked = 0, was = 0;
    bool steady = false, any = false;
    LONG wide = 0, high = 0;
    Splitter split = {};
    bool can_split = start_split(split), own = false;
    double torn_at = -1e9, stamped = 1e18, gone[9];
    unsigned gones = 0;
    Pace pace, ease; // for splitting, and for cleaning up
    LONG clean = 0, cleaned = 0;
    while (!me->stop) {
        double t = clock_ms();
        if (t - looked > 1000) {
            looked = t;
            HMONITOR m = MonitorFromWindow(window, MONITOR_DEFAULTTONEAREST);
            if (m != on) { on = m; drop(glass); glass = screen_of(m); }
        }
        if (!glass || FAILED(glass->WaitForVBlank()) || clock_ms() - t < .3) nap(clock, 4);
        double v = clock_ms();
        if (was && v - was > 3 && v - was < 45) beat += (v - was - beat) * .02;
        was = v;

        bool fresh = false;
        if (me->wide > 0 && me->high > 0 && (me->wide != wide || me->high != high)) {
            LONG x = me->wide, y = me->high;
            for (Slide &s : line) { drop(s.v); drop(s.sheet); }
            n = 0;
            if (FAILED(me->pane->ResizeBuffers(0, x, y, DXGI_FORMAT_UNKNOWN, 0))) continue;
            D3D11_TEXTURE2D_DESC d = {};
            d.Width = x; d.Height = y; d.MipLevels = d.ArraySize = 1; d.Format = DXGI_FORMAT_B8G8R8A8_UNORM; d.SampleDesc.Count = 1;
            d.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
            bool good = true;
            for (Slide &s : line) good = good && SUCCEEDED(gpu->CreateTexture2D(&d, nullptr, &s.sheet)) && SUCCEEDED(gpu->CreateRenderTargetView(s.sheet, nullptr, &s.v));
            if (!good) continue;
            wide = x; high = y;
            fresh = any;
        }
        if (!wide) continue;
        clean = split.cleans && (!drawn_slowly || patient) && !ease.resting(v) ? cleaning : 0;
        if (clean != cleaned && !n && own) fresh = true; // paused
        cleaned = clean;
        RECT all = { 0, 0, wide, high };
        MFARGB none = { 0, 0, 0, 255 };
        LONGLONG stamp = 0;
        if (fresh) {
            // The window changed size: draw the same picture again, also while paused.
            ID3D11Texture2D *back = nullptr;
            bool drawn = own;
            if (own) { split.lock->Enter(); render(c, split, line[0].v, wide, high, me->halves ? 0 : -1, clean); split.lock->Leave(); }
            else drawn = SUCCEEDED(me->of->TransferVideoFrame(line[0].sheet, nullptr, &all, &none));
            if (drawn && SUCCEEDED(me->pane->GetBuffer(0, __uuidof(ID3D11Texture2D), (void **)&back))) {
                c->CopyResource(back, line[0].sheet);
                back->Release();
                me->pane->Present(0, 0);
            }
        }
        if (me->of->OnVideoStreamTick(&stamp) == S_OK) {
            double due = stamp / 10000.0, raw = v - due;
            if (due > stamped && due - stamped < 200) {
                // The middle one of the last nine, so that a lost picture doesn't count.
                gone[gones++ % 9] = due - stamped;
                if (gones >= 9) {
                    double g[9];
                    memcpy(g, gone, sizeof g);
                    for (int i = 1; i < 9; i++) for (int k = i; k && g[k] < g[k - 1]; k--) { double x = g[k]; g[k] = g[k - 1]; g[k - 1] = x; }
                    InterlockedExchange(&me->apart, (LONG)(g[4] * 1000));
                }
            }
            stamped = due;
            // How far the stream's clock is from ours. Single readings are rough, so they are averaged.
            if (!steady || fabs(raw - off) > 120) { off = raw; steady = true; if (n && line[n - 1].due > due) n = 0; } else off += (raw - off) * .03;
            auto room = [&]() {
                if (n < ROOM) return;
                Slide s = line[0];
                for (int i = 1; i < ROOM; i++) line[i - 1] = line[i];
                line[--n] = s;
                InterlockedIncrement(&me->lost);
            };
            // Only these sizes are ever sent in halves, and never faster than 30 a second.
            DWORD nx = 0, ny = 0;
            double step = (me->step ? me->step : me->apart) / 1000.0;
            if (can_split && !own) split.fresh = true; // what it remembers is old
            bool sized = can_split && SUCCEEDED(me->of->GetNativeVideoSize(&nx, &ny)) && nx > 16 && ny > 16;
            bool splits = sized && !pace.resting(v) && step > 32 && (ny == 1080 || ny == 1088 || ny == 576 || ny == 480 || ny == 486);
            // Larger pictures are sent with data to spare, and cleaning them is four times the work.
            if (!sized || nx * ny > 1920 * 1088) clean = 0;
            own = (splits || clean) && take(me->of, c, split, nx, ny);
            if (own) {
                split.lock->Enter();
                double part = splits ? tears(c, split) : -1;
                if (part * 1e6 > me->torn) InterlockedExchange(&me->torn, (LONG)(part * 1e6));
                if (part > .0001) torn_at = v;
                // A computer too slow for this shows whole pictures instead.
                // Cleaning up goes first, so splitting is only judged without it.
                if (!patient && clean) {
                    if (!ease.fine(v, me->lost)) { fprintf(stderr, "video: too slow to clean pictures up\n"); fflush(stderr); }
                    pace.from = pace.seen = 0; pace.bad = 0;
                } else if (!patient && me->halves && !pace.fine(v, me->lost)) { fprintf(stderr, "video: too slow to split pictures\n"); fflush(stderr); }
                // A still scene has no torn edges, so remember for a while.
                bool halves = splits && (fielded || v - torn_at < 10000);
                InterlockedExchange(&me->halves, halves);
                InterlockedExchange(&me->split, halves ? 2 : splits ? 1 : pace.resting(v) ? -1 : 0);
                room();
                render(c, split, line[n].v, wide, high, halves ? (me->lower ? 1 : 0) : -1, clean);
                line[n++].due = due;
                if (halves) {
                    room();
                    render(c, split, line[n].v, wide, high, me->lower ? 0 : 1, clean);
                    line[n++].due = due + step / 2;
                }
                split.lock->Leave();
            } else {
                InterlockedExchange(&me->halves, 0);
                InterlockedExchange(&me->split, can_split && !pace.resting(v) ? 0 : -1);
                room();
                if (SUCCEEDED(me->of->TransferVideoFrame(line[n].sheet, nullptr, &all, &none))) line[n++].due = due;
            }
        }
        // One and a half beats later than the player says leaves room for its rough clock.
        int k = 0;
        while (k < n && line[k].due + off + beat * 1.5 <= v) k++;
        if (!k) continue;
        // Two are due after a missed beat. If the screen is faster than the stream, there is room to catch up.
        while (k > 1 && v - (line[0].due + off + beat * 1.5) < beat * 2) k--;
        if (k > 1) InterlockedExchangeAdd(&me->lost, k - 1);
        Slide s = line[k - 1];
        ID3D11Texture2D *back = nullptr;
        if (SUCCEEDED(me->pane->GetBuffer(0, __uuidof(ID3D11Texture2D), (void **)&back))) {
            c->CopyResource(back, s.sheet);
            back->Release();
            me->pane->Present(1, 0);
            InterlockedIncrement(&me->shown);
            shown_one(me, v, any ? s.due - last : 0, before);
            any = true;
            last = s.due;
        }
        // The ones that were shown go to the end, to be used again.
        for (int r = 0; r < k; r++) { Slide f = line[0]; for (int i = 1; i < ROOM; i++) line[i - 1] = line[i]; line[ROOM - 1] = f; }
        n -= k;
    }
    for (Slide &s : line) { drop(s.v); drop(s.sheet); }
    end_split(split);
    drop(glass);
    drop(c);
    if (lane) AvRevertMmThreadCharacteristics(lane);
    if (clock) CloseHandle(clock);
    return 0;
}

// Only times the pictures that Windows' player shows.
static DWORD WINAPI watch_pictures(void *p) {
    Show *me = (Show *)p;
    HANDLE clock = CreateWaitableTimerExW(nullptr, nullptr, 0x2, TIMER_ALL_ACCESS);
    ULONG had = 0;
    double before = 0, apart = 0;
    while (!me->stop) {
        nap(clock, 1);
        PROPVARIANT n;
        PropVariantInit(&n);
        if (FAILED(me->of->GetStatistics(MF_MEDIA_ENGINE_STATISTIC_FRAMES_RENDERED, &n))) continue;
        ULONG now = n.ulVal;
        PropVariantClear(&n);
        if (now == had) continue;
        double at = clock_ms();
        if (before && at - before < 200) apart = apart ? apart + (at - before - apart) * .02 : at - before;
        shown_one(me, at, apart, before);
        had = now;
        InterlockedExchange(&me->shown, (LONG)now);
    }
    if (clock) CloseHandle(clock);
    return 0;
}

static void end_show(void) {
    if (!show) return;
    InterlockedExchange(&show->stop, 1);
    // A screen that is switched off can keep its thread waiting. Better to leave it than to hang.
    if (WaitForSingleObject(show->thread, 1500) == WAIT_OBJECT_0) {
        CloseHandle(show->thread);
        drop(show->of);
        drop(show->pane);
        delete show;
    }
    show = nullptr;
}

static bool start_show(void) {
    if (!engine_ex) return false;
    Show *s = new Show();
    if (way == 0) {
        IDXGIDevice *dx = nullptr;
        IDXGIAdapter *card = nullptr;
        IDXGIFactory2 *maker = nullptr;
        DXGI_SWAP_CHAIN_DESC1 d = {};
        d.Width = 1280; d.Height = 720;
        d.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
        d.SampleDesc.Count = 1;
        d.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        d.BufferCount = 3;
        d.Scaling = DXGI_SCALING_STRETCH;
        d.SwapEffect = DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL;
        d.AlphaMode = DXGI_ALPHA_MODE_IGNORE;
        bool good = ok(gpu->QueryInterface(__uuidof(IDXGIDevice), (void **)&dx), "graphics device") && ok(dx->GetAdapter(&card), "graphics card") &&
                    ok(card->GetParent(__uuidof(IDXGIFactory2), (void **)&maker), "graphics factory") && ok(maker->CreateSwapChainForComposition(gpu, &d, nullptr, &s->pane), "picture") &&
                    ok(screen->SetContent(s->pane), "picture layer");
        drop(maker); drop(card); drop(dx);
        if (!good) { drop(s->pane); delete s; return false; }
    }
    s->of = engine_ex;
    s->of->AddRef();
    s->thread = CreateThread(nullptr, 0, way == 0 ? show_pictures : watch_pictures, s, 0, nullptr);
    if (!s->thread) { drop(s->of); drop(s->pane); delete s; return false; }
    show = s;
    return true;
}

static bool settled;
static ULONGLONG rest_at; // when a live channel ran dry and was stopped to gather some video, or 0
static ULONGLONG rested; // when that last ended
static ULONGLONG shown_at;

// Fits the picture into the room the interface leaves, keeping its shape.
static void place(void) {
    if (!engine || !screen) return;
    RECT c;
    if (!GetClientRect(window, &c)) return;
    double s = scale();
    double x = in_l * s, y = in_t * s, w = fmax(1, c.right - (in_l + in_r) * s), h = fmax(1, c.bottom - (in_t + in_b) * s);
    DWORD ax = 0, ay = 0, nx = 0, ny = 0;
    double pw = w, ph = h;
    if (SUCCEEDED(engine->GetNativeVideoSize(&nx, &ny)) && nx && ny) {
        double shape = (double)nx / ny;
        if (SUCCEEDED(engine->GetVideoAspectRatio(&ax, &ay)) && ax && ay) shape = (double)ax / ay;
        if (w / h > shape) pw = h * shape; else ph = w / shape;
    }
    // Touching the layers while the picture runs can make it stutter, so leave them alone unless
    // something moved. A new player needs a few commits before its picture shows.
    static double was[8];
    const double is[8] = { x, y, w, h, pw, ph, round_by * s, (double)nx };
    bool same = !memcmp(was, is, sizeof was);
    if (same && ears && ears->first && settled) return;
    if (ears && ears->first && !settled) { if (!shown_at) shown_at = GetTickCount64(); settled = GetTickCount64() - shown_at > 1500; }
    memcpy(was, is, sizeof was);
    RECT want = { (LONG)(x + (w - pw) / 2), (LONG)(y + (h - ph) / 2), 0, 0 };
    want.right = want.left + (LONG)lround(pw);
    want.bottom = want.top + (LONG)lround(ph);
    back->SetOffsetX((float)x);
    back->SetOffsetY((float)y);
    D2D_MATRIX_3X2_F m = {};
    m._11 = (float)(w / 16);
    m._22 = (float)(h / 16);
    back->SetTransform(m);
    float curve = (float)(round_by * s);
    edge->SetLeft((float)x); edge->SetTop((float)y); edge->SetRight((float)(x + w)); edge->SetBottom((float)(y + h));
    edge->SetTopLeftRadiusX(curve); edge->SetTopLeftRadiusY(curve); edge->SetTopRightRadiusX(curve); edge->SetTopRightRadiusY(curve);
    edge->SetBottomLeftRadiusX(curve); edge->SetBottomLeftRadiusY(curve); edge->SetBottomRightRadiusX(curve); edge->SetBottomRightRadiusY(curve);
    screen->SetOffsetX((float)want.left);
    screen->SetOffsetY((float)want.top);
    if (way == 0) {
        if (show && nx) { InterlockedExchange(&show->high, want.bottom - want.top); InterlockedExchange(&show->wide, want.right - want.left); }
    } else if (engine_ex && !EqualRect(&want, &placed)) {
        RECT size = { 0, 0, want.right - want.left, want.bottom - want.top };
        MFARGB none = { 0, 0, 0, 255 };
        if (SUCCEEDED(engine_ex->UpdateVideoStream(nullptr, &size, &none)) && nx) placed = want;
    }
    // The player puts its picture in the layer from another thread; this makes it show.
    comp->Commit();
}

static void stop(void) {
    end_show();
    if (panel && screen) { root->RemoveVisual(panel); panel->RemoveVisual(screen); }
    if (engine) engine->Shutdown();
    drop(engine_ex);
    drop(engine);
    drop(ears);
    drop(screen);
    if (comp) comp->Commit();
    SetThreadExecutionState(rest());
}

extern "C" {

int32_t tv_attach(void) {
    if (window) return 1;
    HWND found = nullptr;
    EnumThreadWindows(GetCurrentThreadId(), pick, (LPARAM)&found);
    if (!found) return 0;
    window = found;
    SetWindowSubclass(window, smallest, 1, 0);
    // Windows remembers icons by file name, so after an update it would go on showing the old one.
    wchar_t self[MAX_PATH];
    DWORD n = GetModuleFileNameW(nullptr, self, MAX_PATH);
    if (n && n < MAX_PATH) SHChangeNotify(SHCNE_UPDATEITEM, SHCNF_PATHW | SHCNF_FLUSHNOWAIT, self, nullptr);
    // The title bar in the window's own colours. Windows 10 only knows dark or light.
    BOOL dark = TRUE;
    COLORREF bar = RGB(0x1a, 0x17, 0x1d), ink = RGB(0xa3, 0x9b, 0xa4);
    DwmSetWindowAttribute(window, 20 /* DWMWA_USE_IMMERSIVE_DARK_MODE */, &dark, sizeof dark);
    DwmSetWindowAttribute(window, 35 /* DWMWA_CAPTION_COLOR */, &bar, sizeof bar);
    DwmSetWindowAttribute(window, 36 /* DWMWA_TEXT_COLOR */, &ink, sizeof ink);
    DwmSetWindowAttribute(window, 34 /* DWMWA_BORDER_COLOR */, &bar, sizeof bar);
    char how[8] = "";
    if (GetEnvironmentVariableA("BLOOD_IPTV_SHOW", how, sizeof how)) way = how[0] - '0';
    patient = GetEnvironmentVariableA("BLOOD_IPTV_PATIENT", how, sizeof how) > 0;
    if (way == 2) timeBeginPeriod(1);
    broken = !make_player_parts();
    return 1;
}

void tv_inset(double l, double t, double r, double b, double radius, int32_t rgb) {
    in_l = l; in_t = t; in_r = r; in_b = b; round_by = radius;
    if (base && !broken && (!around || frame_rgb != rgb)) {
        frame_rgb = rgb;
        drop(around);
        if (make_sheet(rgb, &around)) base->SetContent(around);
        comp->Commit();
    }
    if (window) place();
}

void tv_open(const uint8_t *url, size_t n) {
    if (!window || broken) return;
    stop();
    told = aiming = settled = false;
    rest_at = 0;
    shown_at = 0;
    InterlockedExchange(&fielded, 0);
    SetRectEmpty(&placed);
    ears = new Ears();
    IMFAttributes *a = nullptr;
    if (!ok(comp->CreateVisual(&screen), "layer") || !ok(MFCreateAttributes(&a, 4), "player settings")) return;
    a->SetUnknown(MF_MEDIA_ENGINE_CALLBACK, ears);
    a->SetUnknown(MF_MEDIA_ENGINE_DXGI_MANAGER, manager);
    if (way) a->SetUnknown(MF_MEDIA_ENGINE_PLAYBACK_VISUAL, screen);
    a->SetUINT32(MF_MEDIA_ENGINE_VIDEO_OUTPUT_FORMAT, DXGI_FORMAT_B8G8R8A8_UNORM);
    HRESULT hr = factory->CreateInstance(0, a, &engine);
    a->Release();
    if (!ok(hr, "player")) return;
    engine->QueryInterface(__uuidof(IMFMediaEngineEx), (void **)&engine_ex);
    int wide = MultiByteToWideChar(CP_UTF8, 0, (const char *)url, (int)n, nullptr, 0);
    BSTR address = SysAllocStringLen(nullptr, (UINT)wide);
    if (!address) return;
    MultiByteToWideChar(CP_UTF8, 0, (const char *)url, (int)n, address, wide);
    if (!start_show()) return;
    panel->AddVisual(screen, TRUE, back);
    root->AddVisual(panel, TRUE, base);
    engine->SetMuted(muted);
    engine->SetAutoPlay(TRUE);
    ok(engine->SetSource(address), "opening");
    SysFreeString(address);
    engine->Play();
    place();
}

void tv_close(void) { if (window) stop(); }
void tv_clean(int32_t much) { InterlockedExchange(&cleaning, much); }
void tv_halves(int32_t on) { InterlockedExchange(&fielded, on != 0); }
void tv_breathe(void) {} // Blood's own loop already delivers the window's messages.
void tv_play(int32_t on) { rest_at = 0; if (engine) { if (on) engine->Play(); else engine->Pause(); } }
void tv_pointer(int32_t on) {
    if (on) { unseen = false; return; }
    if (!unseen && GetForegroundWindow() == window) { unseen = true; SetCursor(nullptr); }
}
int32_t tv_small(int32_t on) {
    if (!window) return 0;
    if (small_on == (on != 0)) return 1;
    if (on) {
        LONG_PTR style = GetWindowLongPtrW(window, GWL_STYLE);
        if (!(style & WS_THICKFRAME)) return 0; // still in full screen
        usual.length = sizeof usual;
        if (!GetWindowPlacement(window, &usual)) return 0;
        if (IsZoomed(window) || IsIconic(window)) ShowWindow(window, SW_RESTORE);
        usual_style = GetWindowLongPtrW(window, GWL_STYLE);
        MONITORINFO m = {};
        m.cbSize = sizeof m;
        if (IsRectEmpty(&corner) || !MonitorFromRect(&corner, MONITOR_DEFAULTTONULL)) {
            if (!GetMonitorInfoW(MonitorFromWindow(window, MONITOR_DEFAULTTONEAREST), &m)) return 0;
            LONG x = (LONG)(426 * scale()), y = (LONG)(240 * scale()), gap = (LONG)(24 * scale());
            corner = { m.rcWork.right - x - gap, m.rcWork.bottom - y - gap, m.rcWork.right - gap, m.rcWork.bottom - gap };
        }
        small_on = true;
        SetWindowLongPtrW(window, GWL_STYLE, usual_style & ~(LONG_PTR)(WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX | WS_MAXIMIZEBOX));
        SetWindowPos(window, HWND_TOPMOST, corner.left, corner.top, corner.right - corner.left, corner.bottom - corner.top, SWP_FRAMECHANGED);
    } else {
        GetWindowRect(window, &corner);
        small_on = held = false;
        SetWindowLongPtrW(window, GWL_STYLE, usual_style);
        SetWindowPos(window, HWND_NOTOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_FRAMECHANGED);
        SetWindowPlacement(window, &usual);
    }
    place();
    return 1;
}

int32_t tv_carry(int32_t step) {
    POINT p;
    if (!window || !small_on || !GetCursorPos(&p)) return 0;
    if (step == 0) {
        RECT r;
        GetWindowRect(window, &r);
        held = true; carried = false; held_at = p; held_from = { r.left, r.top };
    }
    if (!held) return 0;
    LONG x = p.x - held_at.x, y = p.y - held_at.y;
    if (labs(x) + labs(y) > (LONG)(4 * scale())) carried = true;
    if (carried) SetWindowPos(window, nullptr, held_from.x + x, held_from.y + y, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE);
    if (step == 2) held = false;
    return carried;
}
void tv_mute(int32_t on) { muted = on != 0; if (engine) engine->SetMuted(muted); }

void tv_awake(int32_t on) {
    if (awake == (on != 0)) return;
    awake = on != 0;
    if (!engine) SetThreadExecutionState(rest());
}

void tv_seek(double at) {
    // Dragging asks for dozens of jumps, and the player hangs when they pile up.
    aim = at;
    aimed = GetTickCount64();
    aiming = true;
}

void tv_state(TvState *out) {
    *out = TvState();
    POINT p;
    if (GetCursorPos(&p) && (p.x != mouse.x || p.y != mouse.y)) { mouse = p; moved = GetTickCount64(); }
    out->idle = (GetTickCount64() - moved) / 1000.0;
    // The small window lies over other work, where the mouse moves all the time.
    RECT mine;
    if (small_on && !held && GetWindowRect(window, &mine) && !PtInRect(&mine, mouse)) out->idle = 1000;
    if (broken) out->failed = 1;
    if (!engine) return;
    place();
    if (aiming && engine_ex && GetTickCount64() - aimed >= 200 && !engine->IsSeeking() && engine->GetReadyState() >= MF_MEDIA_ENGINE_READY_HAVE_METADATA) {
        aiming = false;
        engine_ex->SetCurrentTimeEx(aim, MF_MEDIA_ENGINE_SEEK_MODE_APPROXIMATE);
    }
    out->pos = aiming || engine->IsSeeking() ? aim : engine->GetCurrentTime();
    IMFMediaTimeRange *r = nullptr;
    if (SUCCEEDED(engine->GetSeekable(&r)) && r) {
        DWORD n = r->GetLength();
        if (n) { r->GetStart(0, &out->start); r->GetEnd(n - 1, &out->end); }
        r->Release();
    }
    if (!isfinite(out->end)) out->end = out->pos;
    out->ready = engine->GetReadyState() >= MF_MEDIA_ENGINE_READY_HAVE_CURRENT_DATA;
    out->visible = ears->first != 0 && (way || (show && show->shown > 0));
    DWORD nx = 0, ny = 0;
    if (SUCCEEDED(engine->GetNativeVideoSize(&nx, &ny))) { out->wide = (int32_t)nx; out->high = (int32_t)ny; }
    if (engine_ex) {
        PROPVARIANT n;
        PropVariantInit(&n);
        if (SUCCEEDED(engine_ex->GetStatistics(MF_MEDIA_ENGINE_STATISTIC_FRAMES_RENDERED, &n))) out->shown = n.ulVal;
        PropVariantClear(&n);
        if (SUCCEEDED(engine_ex->GetStatistics(MF_MEDIA_ENGINE_STATISTIC_FRAMES_DROPPED, &n))) out->missed = n.ulVal;
        PropVariantClear(&n);
        DWORD streams = 0;
        if (SUCCEEDED(engine_ex->GetNumberOfStreams(&streams))) for (DWORD i = 0; i < streams; i++) {
            if (SUCCEEDED(engine_ex->GetStreamAttribute(i, MF_MT_FRAME_RATE, &n)) && n.vt == VT_UI8 && n.uhVal.LowPart) out->rate = (double)n.uhVal.HighPart / n.uhVal.LowPart;
            PropVariantClear(&n);
            if (SUCCEEDED(engine_ex->GetStreamAttribute(i, MF_MT_INTERLACE_MODE, &n)) && n.vt == VT_UI4) out->laced = (int32_t)n.ulVal;
            PropVariantClear(&n);
        }
    }
    if (show) {
        InterlockedExchange(&show->lower, out->laced == 4 /* MFVideoInterlace_FieldInterleavedLowerFirst */);
        InterlockedExchange(&show->step, out->rate > 0 ? (LONG)(1e6 / out->rate) : 0);
        if (out->rate <= 0 && show->apart > 0) out->rate = 1e6 / show->apart;
        out->laced = show->halves;
        if (out->laced) out->rate *= 2;
        if (way == 0) { out->shown = show->shown; out->missed += show->lost; }
        out->split = show->split;
        out->torn = InterlockedExchange(&show->torn, 0);
        out->early = show->early;
        out->late = show->late;
    }
    if (SUCCEEDED(engine->GetBuffered(&r)) && r) {
        for (DWORD i = 0; i < r->GetLength(); i++) {
            double a = 0, b = 0;
            r->GetStart(i, &a); r->GetEnd(i, &b);
            if (a <= out->pos + .5 && b > out->pos) out->ahead = b - out->pos;
        }
        r->Release();
    }
    // The player doesn't always tell when it goes on. Half a second of steady movement says so too.
    static double at;
    static ULONGLONG since;
    double by = out->pos - at;
    if (!ears->waiting || aiming || engine->IsSeeking() || by <= 0 || by > 1) since = GetTickCount64();
    else if (GetTickCount64() - since > 500) InterlockedExchange(&ears->waiting, 0);
    at = out->pos;
    out->playing = !engine->IsPaused() && !engine->IsEnded();
    // A live channel that runs dry would go on with the next bit of video and run dry again at once.
    // One wait of a few seconds puts enough in hand to prevent the ones after it.
    ULONGLONG now = GetTickCount64();
    if (rest_at) {
        if (aiming || (now - rest_at > 3000 && out->ahead >= 4) || now - rest_at > 6000) { rest_at = 0; rested = now; InterlockedExchange(&ears->waiting, 0); engine->Play(); }
        out->playing = 1;
    } else if (ears->waiting && out->playing && out->visible && !aiming && !engine->IsSeeking() && out->end - out->pos < 6 && out->end - out->start > 60 && out->ahead < 1 && now - rested > 5000) {
        rest_at = now;
        engine->Pause();
    }
    out->waiting = rest_at || ears->waiting;
    IMFMediaError *e = nullptr;
    if (SUCCEEDED(engine->GetError(&e)) && e) {
        out->failed = 1;
        if (!told) {
            told = true;
            fprintf(stderr, "player: error %u %08lx\n", (unsigned)e->GetErrorCode(), (unsigned long)e->GetExtendedErrorCode());
            fflush(stderr);
        }
        e->Release();
    }
    // Keep the screen awake while something is on it.
    SetThreadExecutionState(out->playing ? ES_CONTINUOUS | ES_DISPLAY_REQUIRED | ES_SYSTEM_REQUIRED : rest());
}

// Opens a page in the browser.
void tv_browse(const uint8_t *url, size_t n) {
    wchar_t w[512];
    int k = MultiByteToWideChar(CP_UTF8, 0, (const char *)url, (int)n, w, 511);
    if (k <= 0) return;
    w[k] = 0;
    ShellExecuteW(nullptr, L"open", w, nullptr, nullptr, SW_SHOWNORMAL);
}
// Windows has no HEVC decoder of its own: it comes with the PC or from the Microsoft Store. Its
// player turns MPEG-2 streams down whatever is installed.
int32_t tv_plays(int32_t kind) {
    if (kind == 0x01 || kind == 0x02) return 0;
    if (kind != 0x24) return 1;
    MFT_REGISTER_TYPE_INFO in = { MFMediaType_Video, MFVideoFormat_HEVC };
    IMFActivate **found = nullptr;
    UINT32 n = 0;
    if (FAILED(MFTEnumEx(MFT_CATEGORY_VIDEO_DECODER, MFT_ENUM_FLAG_SYNCMFT | MFT_ENUM_FLAG_ASYNCMFT | MFT_ENUM_FLAG_HARDWARE | MFT_ENUM_FLAG_LOCALMFT, &in, nullptr, &found, &n))) return 0;
    for (UINT32 i = 0; i < n; i++) found[i]->Release();
    CoTaskMemFree(found);
    return n > 0;
}
uint64_t tv_picture(uint64_t, int32_t, int32_t) { return 0; } // only Linux needs it
// This computer's time zone at a moment, in seconds ahead of UTC.
int32_t tv_zone(double at) {
    ULONGLONG n = (ULONGLONG)((at + 11644473600.0) * 1e7);
    FILETIME f = { (DWORD)n, (DWORD)(n >> 32) }, g;
    SYSTEMTIME utc, here;
    if (!FileTimeToSystemTime(&f, &utc) || !SystemTimeToTzSpecificLocalTime(nullptr, &utc, &here) || !SystemTimeToFileTime(&here, &g)) return 0;
    LONGLONG local = (LONGLONG)(((ULONGLONG)g.dwHighDateTime << 32) | g.dwLowDateTime);
    return (int32_t)lround((double)(local - (LONGLONG)n) / 1e7);
}

}
