// Plays a video in a bare window, in each of the ways the app can show it, and tells how evenly
// the pictures came. Use: smooth-test.exe <file or address> [seconds]
#include "../app/tv_win.cpp"
#include <stdlib.h>
static TvState spin(double secs) {
    TvState s; double until = clock_ms() + secs * 1000; MSG m;
    do { while (PeekMessageW(&m, nullptr, 0, 0, PM_REMOVE)) { TranslateMessage(&m); DispatchMessageW(&m); } tv_state(&s); Sleep(50); } while (clock_ms() < until);
    return s;
}
// Runs the splitter on a made-up torn picture: a white bar that moves 8 to the right between halves.
static bool shaking;
static void self_test() {
    Splitter s = {};
    ID3D11DeviceContext *c; gpu->GetImmediateContext(&c);
    printf("shaders %d\n", start_split(s));
    const UINT W = 256, H = 128;
    make(s.now, W, H); make(s.then, W, H); make(s.half, W, H); make(s.spots, W / 4, H / 4); s.wide = W; s.high = H;
    static uint32_t a[W * H], b[W * H];
    for (UINT y = 0; y < H; y++) for (UINT x = 0; x < W; x++) { UINT at = y & 1 ? 108 : 100; a[y * W + x] = x >= at && x < at + 40 ? 0xffffffff : 0xff000000; at -= 16; b[y * W + x] = x >= at && x < at + 40 ? 0xffffffff : 0xff000000; }
    c->UpdateSubresource(s.now.t, 0, nullptr, a, W * 4, 0); c->UpdateSubresource(s.then.t, 0, nullptr, b, W * 4, 0);
    tears(c, s); c->Flush(); Sleep(200); printf("part %.4f\n", tears(c, s));
    D3D11_TEXTURE2D_DESC d; s.half.t->GetDesc(&d); d.Usage = D3D11_USAGE_STAGING; d.BindFlags = 0; d.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    ID3D11Texture2D *r; gpu->CreateTexture2D(&d, nullptr, &r);
    for (int h = 0; h < 2; h++) {
        Sheet out = {}; make(out, W, H);
        render(c, s, out.v, W, H, h);
        c->CopyResource(r, out.t);
        D3D11_MAPPED_SUBRESOURCE m; c->Map(r, 0, D3D11_MAP_READ, 0, &m);
        printf("half %d:", h);
        for (UINT y = 60; y < 64; y++) { const uint8_t *q = (const uint8_t *)m.pData + y * m.RowPitch; int first = -1, last = -1; for (UINT x = 0; x < W; x++) if (q[x * 4] > 128) { if (first < 0) first = x; last = x; } printf(" %d-%d", first, last); }
        printf("\n"); c->Unmap(r, 0);
    }
    // The same bar, now with colour, which alternates every two lines.
    for (int back = 0; back < 2; back++) for (UINT y = 0; y < H; y++) for (UINT x = 0; x < W; x++) {
        UINT l = (y & 1 ? 108 : 100) - back * 16, q = ((y >> 1) & 1 ? 108 : 100) - back * 16;
        double v = x >= l && x < l + 40 ? .6 : .3, k = x >= q && x < q + 40 ? .3 : 0;
        (back ? b : a)[y * W + x] = 0xff000000 | (uint32_t)((v + k) * 255) << 16 | (uint32_t)((v - k * .5094) * 255) << 8 | (uint32_t)(v * 255);
    }
    c->UpdateSubresource(s.now.t, 0, nullptr, a, W * 4, 0); c->UpdateSubresource(s.then.t, 0, nullptr, b, W * 4, 0);
    for (int h = 0; h < 2; h++) {
        Sheet out = {}; make(out, W, H); render(c, s, out.v, W, H, h); c->CopyResource(r, out.t);
        D3D11_MAPPED_SUBRESOURCE m; c->Map(r, 0, D3D11_MAP_READ, 0, &m);
        printf("colour half %d:", h);
        for (UINT y = 60; y < 64; y++) { const uint8_t *q = (const uint8_t *)m.pData + y * m.RowPitch; int f1 = -1, l1 = -1, f2 = -1, l2 = -1; for (UINT x = 0; x < W; x++) { if (q[x * 4] > 115) { if (f1 < 0) f1 = x; l1 = x; } if (q[x * 4 + 2] - q[x * 4 + 1] > 57) { if (f2 < 0) f2 = x; l2 = x; } } printf(" light %d-%d colour %d-%d;", f1, l1, f2, l2); }
        printf("\n"); c->Unmap(r, 0);
    }
    // How much of fine stripes is left when the picture is made smaller, and that plain ground stays plain.
    const double periods[] = { 3, 4, 5, 6, 8, 1e9 };
    for (double period : periods) {
        for (UINT y = 0; y < H; y++) for (UINT x = 0; x < W; x++) a[y * W + x] = 0xff000000 | (uint32_t)(128 + 80 * sin(y * 6.28318 / period) + .5) * 0x10101;
        c->UpdateSubresource(s.now.t, 0, nullptr, a, W * 4, 0);
        Sheet out = {}; make(out, 147, 74); render(c, s, out.v, 147, 74, -1); D3D11_BOX box = { 0, 0, 0, 147, 74, 1 }; c->CopySubresourceRegion(r, 0, 0, 0, 0, out.t, 0, &box);
        D3D11_MAPPED_SUBRESOURCE m; c->Map(r, 0, D3D11_MAP_READ, 0, &m);
        double sum = 0, sq = 0; for (UINT y = 6; y < 68; y++) { double q = ((const uint8_t *)m.pData + y * m.RowPitch)[70 * 4]; sum += q; sq += q * q; } sum /= 62; c->Unmap(r, 0);
        printf("smaller, stripes of %.0f lines: %.2f left, ground %.0f\n", period, sqrt(fmax(0, sq / 62 - sum * sum)) / 56.6, sum);
    }
    // A still, one line high bright line and letters over a ground that moves. They must look the same in both halves.
    auto ground = [](UINT x, UINT y, int t) { return 60 + 50 * sin((x + t * 5) * .21) * cos(y * .17 + t * .3) + 40 * sin((x * .5 + y + t * 7) * .13); };
    for (int back = 0; back < 2; back++) for (UINT y = 0; y < H; y++) for (UINT x = 0; x < W; x++) {
        double g = ground(x, y, 10 - back * 2 + (y & 1));
        if (y == 40 || y == 71 || (y > 50 && y < 60 && (x / 3 + y) % 4 == 0)) g = 240;
        uint32_t q = (uint32_t)fmin(255, fmax(0, g)); (back ? b : a)[y * W + x] = 0xff000000 | q * 0x10101;
    }
    c->UpdateSubresource(s.now.t, 0, nullptr, a, W * 4, 0); c->UpdateSubresource(s.then.t, 0, nullptr, b, W * 4, 0);
    static uint8_t seen[2][H][W];
    for (int h = 0; h < 2; h++) {
        Sheet out = {}; make(out, W, H); render(c, s, out.v, W, H, h); c->CopyResource(r, out.t);
        D3D11_MAPPED_SUBRESOURCE m; c->Map(r, 0, D3D11_MAP_READ, 0, &m);
        for (UINT y = 0; y < H; y++) for (UINT x = 0; x < W; x++) seen[h][y][x] = ((const uint8_t *)m.pData + y * m.RowPitch)[x * 4];
        c->Unmap(r, 0);
    }
    const int rows[] = { 39, 40, 41, 70, 71, 72 };
    for (int y : rows) { int worst = 0; for (UINT x = 4; x < W - 4; x++) { int g = abs(seen[0][y][x] - seen[1][y][x]); if (g > worst) worst = g; } printf("still line, row %d: differs by up to %d\n", y, worst); if ((y == 40 || y == 71) && worst > 25) shaking = true; }
    fflush(stdout);
}
static double slowest; static const char *slow_at = "";
static void timed(const char *what, double from) { double t = clock_ms() - from; if (t > slowest) { slowest = t; slow_at = what; } if (t > 300) { printf("  slow: %s %.0f ms\n", what, t); fflush(stdout); } }
// Goes back and forth between two videos, at every stage of opening, as a viewer changing quality does.
static void back_and_forth(const char *one, const char *two, int rounds) {
    int pictures = 0, full = 0;
    for (int i = 0; i < rounds; i++) {
        const char *url = i & 1 ? two : one;
        double t = clock_ms(), stay = i % 8 == 7 ? 8000 : 150 + (i * 677) % 3000;
        tv_open((const uint8_t *)url, strlen(url)); timed("open", t);
        TvState s = {}; double from = clock_ms(); MSG m; bool told_halves = false;
        while (clock_ms() - from < stay) {
            t = clock_ms(); while (PeekMessageW(&m, nullptr, 0, 0, PM_REMOVE)) { TranslateMessage(&m); DispatchMessageW(&m); } timed("messages", t);
            t = clock_ms(); tv_state(&s); timed("state", t);
            if (s.visible && !told_halves && !(i & 1)) { t = clock_ms(); tv_halves(1); told_halves = true; timed("halves", t); }
            Sleep(16);
        }
        if (stay == 8000) full++;
        if (s.shown > 0) pictures++;
        printf("round %d, %.0f ms: shown %.0f, halves %d, waiting %d, at %.1f, failed %d\n", i, stay, s.shown, s.split, s.waiting, s.pos, s.failed); fflush(stdout);
    }
    double t = clock_ms(); tv_close(); timed("close", t);
    printf("back and forth %d times, %d with a picture, slowest call: %s %.0f ms\n", rounds, pictures, slow_at, slowest); fflush(stdout);
}
// Losing pictures now and then must leave the splitting on; losing them all the time stops it for a while.
static int burst_test(const char *url) {
    tired_for = 6000;
    tv_open((const uint8_t *)url, strlen(url));
    double from = clock_ms(); TvState s;
    do s = spin(.1); while (!s.visible && !s.failed && clock_ms() - from < 20000);
    tv_halves(1); s = spin(7); printf("before: split %d\n", s.split);
    int bad = s.split != 2;
    for (int i = 0; i < 3; i++) { InterlockedExchangeAdd(&show->lost, 25); s = spin(7); printf("after a burst: split %d\n", s.split); bad |= s.split != 2; }
    bool off = false, back = false;
    for (int i = 0; i < 40; i++) { InterlockedExchangeAdd(&show->lost, off ? 0 : 10); s = spin(.5); if (s.split == -1 && !off) { off = true; printf("off after %.1f s of losing\n", i * .5); } if (off && s.split == 2) back = true; }
    printf("stopped %d, came back %d\n", off, back); fflush(stdout);
    tv_close();
    return bad || !off || !back;
}
int wmain(int n, wchar_t **a) {
    if (n < 2) { printf("smooth-test.exe <file or address> [seconds]\n"); return 1; }
    char url[4096]; WideCharToMultiByte(CP_UTF8, 0, a[1], -1, url, sizeof url, nullptr, nullptr);
    double secs = n > 2 ? _wtof(a[2]) : 20;
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    WNDCLASSW c = {}; c.lpfnWndProc = DefWindowProcW; c.lpszClassName = L"p"; c.hInstance = GetModuleHandleW(nullptr); RegisterClassW(&c);
    CreateWindowExW(0, L"p", L"Smooth test", WS_OVERLAPPEDWINDOW | WS_VISIBLE, 60, 60, n > 2 && _wtof(a[2]) == 0 ? 700 : 1300, n > 2 && _wtof(a[2]) == 0 ? 450 : 800, nullptr, nullptr, c.hInstance, nullptr);
    spin(.5); tv_attach(); if (broken) { printf("no player\n"); return 1; }
    tv_inset(20, 20, 20, 20, 12, 0);
    if (secs == 0) { self_test(); return burst_test(url) || shaking; }
    if (n > 3) { char two[4096]; WideCharToMultiByte(CP_UTF8, 0, a[3], -1, two, sizeof two, nullptr, nullptr); back_and_forth(url, two, (int)secs); return 0; }
    self_test();
    DEVMODEW d = {}; d.dmSize = sizeof d; EnumDisplaySettingsW(nullptr, ENUM_CURRENT_SETTINGS, &d);
    printf("screen %lux%lu at %lu Hz\n", d.dmPelsWidth, d.dmPelsHeight, d.dmDisplayFrequency);
    const char *names[] = { "our own pace", "Windows' player", "Windows' player, finer clock" };
    const int order[] = { 0 };
    for (int k : order) {
        way = k;
        if (k == 2) timeBeginPeriod(1);
        tv_open((const uint8_t *)url, strlen(url));
        double from = clock_ms(); TvState s;
        do s = spin(.1); while (!s.visible && !s.failed && clock_ms() - from < 20000);
        if (!s.visible) { printf("%s: no picture, failed %d\n", names[k], s.failed); continue; }
        tv_halves(1);
        double first = clock_ms() - from;
        spin(3);
        TvState b = s = spin(0); LONG start = gap_count; double t = clock_ms();
        s = spin(secs);
        t = (clock_ms() - t) / 1000;
        LONG got = gap_count - start > 8192 ? 8192 : gap_count - start;
        int bins[13] = {}; double sum = 0, sq = 0;
        for (LONG i = 0; i < got; i++) { double g = gaps[(start + i) & 8191]; sum += g; sq += g * g; bins[g >= 96 ? 12 : (int)(g / 8)]++; }
        double mean = got ? sum / got : 0;
        printf("%s: %dx%d, first picture %.0f ms, %.1f shown a second (stream says %.2f), skipped %.0f, too early %.0f, too late %.0f, gap %.1f ms +- %.1f, halves %d\n   gaps by 8 ms:",
            names[k], s.wide, s.high, first, (s.shown - b.shown) / t, s.rate, s.missed - b.missed, s.early - b.early, s.late - b.late, mean, got ? sqrt(fmax(0, sq / got - mean * mean)) : 0, s.laced);
        for (int x : bins) printf(" %d", x); printf(" apart %ld split %d torn %.0f", show ? show->apart : -1, s.split, s.torn);
        printf("\n"); fflush(stdout);
        tv_close(); spin(.5);
    }
    return 0;
}
