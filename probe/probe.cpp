#include "../app/tv_win.cpp"
#include <stdlib.h>
#include <string.h>
static ULONGLONG t0;
static double now() { return (GetTickCount64() - t0) / 1000.0; }
static TvState spin(double secs) {
    TvState s; ULONGLONG until = GetTickCount64() + (ULONGLONG)(secs * 1000); MSG m;
    do { while (PeekMessageW(&m, nullptr, 0, 0, PM_REMOVE)) { TranslateMessage(&m); DispatchMessageW(&m); } tv_state(&s); Sleep(50); } while (GetTickCount64() < until);
    return s;
}
static void say(const char *w, TvState s) { printf("  %5.1f %-8s pos %7.2f in %7.2f..%7.2f ready %d playing %d shown %.0f missed %.0f %dx%d\n", now(), w, s.pos, s.start, s.end, s.ready, s.playing, s.shown, s.missed, s.wide, s.high); fflush(stdout); }
int main(int n, char **a) {
    WNDCLASSW c = {}; c.lpfnWndProc = DefWindowProcW; c.lpszClassName = L"p"; c.hInstance = GetModuleHandleW(nullptr); RegisterClassW(&c);
    CreateWindowExW(0, L"p", L"p", WS_OVERLAPPEDWINDOW | WS_VISIBLE, 0, 0, 1000, 680, nullptr, nullptr, c.hInstance, nullptr);
    t0 = GetTickCount64(); spin(.5); printf("attach %d broken %d\n", tv_attach(), broken); tv_inset(0, 0, 0, 0, 0, 0);
    bool seeks = !strcmp(a[1], "seek");
    bool quick = !strcmp(a[1], "quick");
    for (int i = 2; i < n; i++) {
        printf("%s\n", a[i]); t0 = GetTickCount64(); tv_open((const uint8_t *)a[i], strlen(a[i])); if (getenv("RT") && engine_ex) printf("real time %08lx\n", engine_ex->SetRealTimeMode(TRUE));
        TvState s; do s = spin(.1); while (!s.visible && !s.failed && now() < 20);
        say("first", s); if (quick) { say("then", spin(2)); continue; }
        if (!seeks) { for (int k = 0; k < 5; k++) say("runs", spin(3)); continue; }
        s = spin(30); say("before", s); tv_seek(s.end - 26);
        for (int k = 0; k < 5; k++) say("back", spin(1.5));
        s = spin(0); tv_seek(s.pos + 14); say("on", spin(3)); say("on", spin(3));
        s = spin(0); tv_seek(s.end - 3); say("live", spin(3)); say("live", spin(9));
    }
}
