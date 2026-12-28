#include <inttypes.h>
#include <stdio.h>

extern uint8_t u64_shr_valid(uint32_t n);
extern uint64_t checked_u64_shr(uint64_t x, uint32_t n);

int main(void) {
    const uint64_t values[] = {
        0, 1, 2, 3, 42, UINT32_MAX, UINT64_C(4294967296), UINT64_C(4294967297),
        UINT64_C(0x5555555555555555), INT64_MAX, UINT64_C(0x8000000000000000),
        UINT64_C(0x8000000000000001), UINT64_C(0xaaaaaaaaaaaaaaaa), UINT64_MAX - 1, UINT64_MAX,
    };
    const uint32_t counts[] = {0, 1, 63, 64, 65, UINT32_MAX};
    size_t calls = 0;
    for (size_t i = 0; i < sizeof values / sizeof values[0]; ++i) {
        uint64_t x = values[i];
        for (size_t j = 0; j < sizeof counts / sizeof counts[0]; ++j) {
            uint32_t n = counts[j];
            unsigned valid = n < 64;
            uint64_t expected = valid ? x / (UINT64_C(1) << n) : 0;
            unsigned status = u64_shr_valid(n);
            uint64_t actual = checked_u64_shr(x, n);
            if (status != valid || actual != expected) {
                fprintf(stderr, "%" PRIu64 " >> %" PRIu32 ": got (%u, %" PRIu64
                        "), expected (%u, %" PRIu64 ")\n", x, n, status, actual, valid, expected);
                return 1;
            }
            calls += 2;
        }
    }
    printf("checked_u64_shr calls=%zu mismatches=0\n", calls);
    return 0;
}
