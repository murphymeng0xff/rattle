#include <inttypes.h>
#include <stdio.h>

extern uint64_t pair_first(uint64_t x, uint64_t y);
extern uint64_t pair_second(uint64_t x, uint64_t y);

int main(void) {
    const uint64_t values[] = {
        0, 1, 42, UINT64_C(0x123456789abcdef0), UINT64_C(1) << 63, UINT64_MAX,
    };
    const size_t n = sizeof values / sizeof values[0];
    size_t pairs = 0;
    for (size_t i = 0; i < n; ++i) {
        for (size_t j = 0; j < n; ++j) {
            uint64_t x = values[i], y = values[j];
            const struct { uint64_t a, b; } ref = {x, y};
            uint64_t first = pair_first(x, y);
            uint64_t second = pair_second(x, y);
            if (first != ref.a || second != ref.b) {
                fprintf(stderr, "pair(%" PRIu64 ", %" PRIu64 "): got (%" PRIu64 ", %" PRIu64
                        "), expected (%" PRIu64 ", %" PRIu64 ")\n", x, y, first, second, ref.a, ref.b);
                return 1;
            }
            ++pairs;
        }
    }
    printf("pair pairs=%zu calls=%zu mismatches=0\n", pairs, 2 * pairs);
    return 0;
}
