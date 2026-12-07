/* Standalone Linux initramfs smoke-test init; no network or device access. */
#if defined(__arm__)
#define NR_WRITE 4
#define NR_EXIT 1
#define NR_GETPID 20
#define NR_PAUSE 29
static inline long call(long nr, long a, long b, long c) {
    register long r0 __asm__("r0") = a;
    register long r1 __asm__("r1") = b;
    register long r2 __asm__("r2") = c;
    register long r7 __asm__("r7") = nr;
    __asm__ volatile("svc 0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory", "cc");
    return r0;
}
#elif defined(__x86_64__)
#define NR_WRITE 1
#define NR_EXIT 60
#define NR_GETPID 39
#define NR_PAUSE 34
static inline long call(long nr, long a, long b, long c) {
    long result;
    __asm__ volatile("syscall" : "=a"(result) : "a"(nr), "D"(a), "S"(b), "d"(c) : "rcx", "r11", "memory");
    return result;
}
#else
#error Unsupported reference architecture
#endif

static void emit(const char *s, unsigned long len) {
    while (len) {
        long n = call(NR_WRITE, 1, (long)s, (long)len);
        if (n == -4) continue; /* EINTR */
        if (n <= 0) break;
        s += n;
        len -= (unsigned long)n;
    }
}
#define SAY(s) emit(s, sizeof(s) - 1)

__attribute__((noreturn)) void _start(void) {
    if (call(NR_GETPID, 0, 0, 0) != 1) {
        SAY("reference-init: userspace smoke test OK\n");
        call(NR_EXIT, 0, 0, 0);
    } else {
        SAY("reference-init: PID 1 reached\n");
    }
    /* PID 1 must not exit. Nothing is mounted, written or exposed. */
    for (;;) call(NR_PAUSE, 0, 0, 0);
}
