#include <inttypes.h>
#include <stdio.h>

extern int32_t u64_lt(uint64_t a, uint64_t b);

int main(void) {
    const uint64_t high = UINT64_C(1) << 63;
    const uint64_t values[] = {
        0, 1, UINT32_MAX, UINT64_C(4294967296), UINT64_C(4294967297),
        high - 2, high - 1, high, high + 1, UINT64_MAX - 1, UINT64_MAX,
    };
    const size_t n = sizeof values / sizeof values[0];
    size_t pairs = 0;
    for (size_t i = 0; i < n; ++i) {
        for (size_t j = 0; j < n; ++j) {
            uint64_t a = values[i], b = values[j];
            int32_t actual = u64_lt(a, b);
            if (actual != (a < b)) {
                fprintf(stderr, "%" PRIu64 " < %" PRIu64 ": got %" PRId32 ", expected %d\n",
                        a, b, actual, a < b);
                return 1;
            }
            ++pairs;
        }
    }
    printf("u64_lt pairs=%zu mismatches=0\n", pairs);
    return 0;
}
