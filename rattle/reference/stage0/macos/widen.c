#include <inttypes.h>
#include <stdio.h>

extern int64_t widen(int32_t x);

int main(void) {
    const int32_t values[] = {
        INT32_MIN, INT32_MIN + 1, -123456789, -1, 0, 1, 123456789, INT32_MAX - 1, INT32_MAX,
    };
    const size_t n = sizeof values / sizeof values[0];
    for (size_t i = 0; i < n; ++i) {
        int64_t expected = (int64_t)values[i];
        int64_t actual = widen(values[i]);
        if (actual != expected) {
            fprintf(stderr, "widen(%" PRId32 "): got %" PRId64 ", expected %" PRId64 "\n",
                    values[i], actual, expected);
            return 1;
        }
    }
    printf("widen values=%zu mismatches=0\n", n);
    return 0;
}
