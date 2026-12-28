#include <inttypes.h>
#include <stdio.h>

extern int64_t checked_narrow(int64_t x);

int main(void) {
    const int64_t lo = INT32_MIN, hi = INT32_MAX;
    const int64_t values[] = {
        INT64_MIN, lo - 1, lo, lo + 1, -1, 0, 1, hi - 1, hi, hi + 1, INT64_MAX,
    };
    const size_t n = sizeof values / sizeof values[0];
    for (size_t i = 0; i < n; ++i) {
        int64_t x = values[i];
        int64_t expected = lo <= x && x <= hi ? x : hi + 1;
        int64_t actual = checked_narrow(x);
        if (actual != expected) {
            fprintf(stderr, "checked_narrow(%" PRId64 "): got %" PRId64 ", expected %" PRId64 "\n",
                    x, actual, expected);
            return 1;
        }
    }
    printf("checked_narrow values=%zu mismatches=0\n", n);
    return 0;
}
