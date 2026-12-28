#include <inttypes.h>
#include <stdio.h>

extern int64_t i64_shr(int64_t x, uint32_t n);

int main(void) {
    const int64_t values[] = {
        INT64_MIN, INT64_MIN + 1, -INT64_C(4294967297), -42, -3, -2, -1,
        0, 1, 2, 3, 42, INT64_C(4294967297), INT64_MAX - 1, INT64_MAX,
    };
    size_t calls = 0;
    for (size_t i = 0; i < sizeof values / sizeof values[0]; ++i) {
        int64_t x = values[i];
        for (uint32_t n = 0; n < 64; ++n) {
            uint64_t d = UINT64_C(1) << n;
            // Floor division without negating INT64_MIN or shifting a negative value.
            int64_t expected = x < 0 ? -1 - (int64_t)((uint64_t)(-1 - x) / d)
                                     : (int64_t)((uint64_t)x / d);
            int64_t actual = i64_shr(x, n);
            if (actual != expected) {
                fprintf(stderr, "%" PRId64 " >> %" PRIu32 ": got %" PRId64 ", expected %" PRId64 "\n",
                        x, n, actual, expected);
                return 1;
            }
            ++calls;
        }
    }
    printf("i64_shr calls=%zu mismatches=0\n", calls);
    return 0;
}
