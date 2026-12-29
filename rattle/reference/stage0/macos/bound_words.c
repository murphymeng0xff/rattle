#include <stdint.h>
#include <stdio.h>

extern uint32_t bound_first(uint32_t, uint32_t);
extern uint32_t bound_last(uint32_t, uint32_t);
extern uint32_t bound_literal_first(uintptr_t);
extern uint32_t bound_literal_last(uintptr_t);

int main(void) {
    const uint32_t values[] = {0, 1, 0x7fffffff, 0x80000000, 0x80000001,
                               0x55555555, 0xaaaaaaaa, UINT32_MAX};
    const size_t count = sizeof values / sizeof values[0];
    unsigned pairs = 0, mismatches = 0;
    for (size_t i = 0; i < count; ++i) {
        for (size_t j = 0; j < count; ++j) {
            const uint32_t x = values[i], y = values[j];
            const uintptr_t unused = ((uintptr_t)x << 32) | y;
            mismatches += bound_first(x, y) != x;
            mismatches += bound_last(x, y) != y;
            mismatches += bound_literal_first(unused) != 0x80000001;
            mismatches += bound_literal_last(unused) != UINT32_MAX;
            ++pairs;
        }
    }
    printf("bound_words pairs=%u calls=%u mismatches=%u\n", pairs, 4 * pairs, mismatches);
    return mismatches != 0;
}
