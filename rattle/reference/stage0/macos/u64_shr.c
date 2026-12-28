#include <inttypes.h>
#include <stdio.h>

extern uint64_t u64_shr(uint64_t x, uint32_t n);

int main(void) {
    const uint64_t values[] = {
        0, 1, 2, 3, 42, UINT32_MAX, UINT64_C(4294967296), UINT64_C(4294967297),
        UINT64_C(0x5555555555555555), INT64_MAX, UINT64_C(0x8000000000000000),
        UINT64_C(0x8000000000000001), UINT64_C(0xaaaaaaaaaaaaaaaa), UINT64_MAX - 1, UINT64_MAX,
    };
    size_t calls = 0;
    for (size_t i = 0; i < sizeof values / sizeof values[0]; ++i) {
        uint64_t x = values[i];
        for (uint32_t n = 0; n < 64; ++n) {
            uint64_t expected = x / (UINT64_C(1) << n);
            uint64_t actual = u64_shr(x, n);
            if (actual != expected) {
                fprintf(stderr, "%" PRIu64 " >> %" PRIu32 ": got %" PRIu64 ", expected %" PRIu64 "\n",
                        x, n, actual, expected);
                return 1;
            }
            ++calls;
        }
    }
    printf("u64_shr calls=%zu mismatches=0\n", calls);
    return 0;
}
