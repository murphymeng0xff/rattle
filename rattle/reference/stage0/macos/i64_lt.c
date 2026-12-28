#include <inttypes.h>
#include <stdio.h>

extern int32_t i64_lt(int64_t a, int64_t b);

int main(void) {
    const int64_t values[] = {
        INT64_MIN, INT64_MIN + 1, -INT64_C(4294967296), INT32_MIN, 0,
        INT32_MAX, INT64_C(4294967296), INT64_MAX - 1, INT64_MAX,
    };
    const size_t n = sizeof values / sizeof values[0];
    size_t pairs = 0;
    for (size_t i = 0; i < n; ++i) {
        for (size_t j = 0; j < n; ++j) {
            int64_t a = values[i], b = values[j];
            int32_t actual = i64_lt(a, b);
            if (actual != (a < b)) {
                fprintf(stderr, "%" PRId64 " < %" PRId64 ": got %" PRId32 ", expected %d\n",
                        a, b, actual, a < b);
                return 1;
            }
            ++pairs;
        }
    }
    printf("i64_lt pairs=%zu mismatches=0\n", pairs);
    return 0;
}
