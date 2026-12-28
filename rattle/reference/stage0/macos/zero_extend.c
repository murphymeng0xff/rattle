#include <inttypes.h>
#include <stdio.h>

extern uint64_t zero_extend(uint32_t x);
extern uint64_t with_high_bits(uint32_t x);

// Keep w0 intact and tail-call the generated function with all upper bits set.
__asm__(".text\n"
        ".p2align 2\n"
        "_with_high_bits:\n"
        "orr x0, x0, #0xffffffff00000000\n"
        "b _zero_extend\n");

int main(void) {
    const uint32_t values[] = {
        0, 1, 0xffff, 0x10000, 0x55555555, 0x7fffffff, 0x80000000,
        0x80000001, 0xaaaaaaaa, UINT32_MAX - 1, UINT32_MAX,
    };
    const size_t n = sizeof values / sizeof values[0];
    for (size_t i = 0; i < n; ++i) {
        uint32_t x = values[i];
        uint64_t expected = (uint64_t)x;
        uint64_t direct = zero_extend(x);
        uint64_t high = with_high_bits(x);
        if (direct != expected || high != expected) {
            fprintf(stderr, "zero_extend(%" PRIu32 "): direct=%" PRIu64
                    " high=%" PRIu64 " expected=%" PRIu64 "\n", x, direct, high, expected);
            return 1;
        }
    }
    printf("zero_extend calls=%zu mismatches=0\n", 2 * n);
    return 0;
}
