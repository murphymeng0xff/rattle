#include <stdint.h>
#include <stdio.h>

extern uint32_t word_first(uint32_t, uint32_t);
extern uint32_t word_last(uint32_t, uint32_t);
extern uint32_t literal_word_first(uintptr_t);
extern uint32_t literal_word_last(uintptr_t);

int main(void) {
    const uint32_t values[] = {0, 1, 255, 256, 0x12345678, INT32_MAX, 0x80000000, UINT32_MAX};
    const uint32_t literals[] = {0x80000001, UINT32_MAX};
    const size_t n = sizeof values / sizeof values[0];
    unsigned pairs = 0, mismatches = 0;
    for (size_t i = 0; i < n; ++i) {
        for (size_t j = 0; j < n; ++j) {
            const uint32_t a[] = {values[i], values[j]};
            const uintptr_t unused = ((uintptr_t)a[0] << 32) | a[1];
            mismatches += word_first(a[0], a[1]) != a[0];
            mismatches += word_last(a[0], a[1]) != a[1];
            mismatches += literal_word_first(unused) != literals[0];
            mismatches += literal_word_last(unused) != literals[1];
            ++pairs;
        }
    }
    printf("words pairs=%u calls=%u mismatches=%u\n", pairs, 4 * pairs, mismatches);
    return mismatches != 0;
}
