// Plays a video in a bare window, in each of the ways the app can show it, and tells how evenly
// the pictures came. Use: smooth-test.exe <file or address> [seconds]
#include "../app/tv_win.cpp"
#include <stdlib.h>
static TvState spin(double secs) {
    TvState s; double until = clock_ms() + secs * 1000; MSG m;
    do { while (PeekMessageW(&m, nullptr, 0, 0, PM_REMOVE)) { TranslateMessage(&m); DispatchMessageW(&m); } tv_state(&s); Sleep(50); } while (clock_ms() < until);
    return s;
}
int wmain(int n, wchar_t **a) {
    if (n < 2) { printf("smooth-test.exe <file or address> [seconds]\n"); return 1; }
    char url[4096]; WideCharToMultiByte(CP_UTF8, 0, a[1], -1, url, sizeof url, nullptr, nullptr);
    double secs = n > 2 ? _wtof(a[2]) : 20;
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    WNDCLASSW c = {}; c.lpfnWndProc = DefWindowProcW; c.lpszClassName = L"p"; c.hInstance = GetModuleHandleW(nullptr); RegisterClassW(&c);
    CreateWindowExW(0, L"p", L"Smooth test", WS_OVERLAPPEDWINDOW | WS_VISIBLE, 60, 60, 1300, 800, nullptr, nullptr, c.hInstance, nullptr);
    spin(.5); tv_attach(); if (broken) { printf("no player\n"); return 1; }
    tv_inset(20, 20, 20, 20, 12, 0);
    DEVMODEW d = {}; d.dmSize = sizeof d; EnumDisplaySettingsW(nullptr, ENUM_CURRENT_SETTINGS, &d);
    printf("screen %lux%lu at %lu Hz\n", d.dmPelsWidth, d.dmPelsHeight, d.dmDisplayFrequency);
    const char *names[] = { "our own pace", "Windows' player", "Windows' player, finer clock" };
    const int order[] = { 1, 0 };
    for (int k : order) {
        way = k;
        if (k == 2) timeBeginPeriod(1);
        tv_open((const uint8_t *)url, strlen(url));
        double from = clock_ms(); TvState s;
        do s = spin(.1); while (!s.visible && !s.failed && clock_ms() - from < 20000);
        if (!s.visible) { printf("%s: no picture, failed %d\n", names[k], s.failed); continue; }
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
        for (int x : bins) printf(" %d", x);
        printf("\n"); fflush(stdout);
        tv_close(); spin(.5);
    }
    return 0;
}
