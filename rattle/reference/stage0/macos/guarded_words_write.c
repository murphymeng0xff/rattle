#include <stdint.h>
#include <stdio.h>

extern uint32_t guarded_write(uint32_t, uint32_t, uint32_t, size_t);
extern uint32_t guarded_write_rev(uint32_t, uint32_t, uint32_t, size_t);
extern uint32_t guarded_write_first(uint32_t, uint32_t, uint32_t, size_t);
extern uint32_t guarded_write_second(uint32_t, uint32_t, uint32_t, size_t);

static uint32_t reference(uint32_t x, uint32_t y, uint32_t z, size_t i, size_t read, uint32_t fallback) {
    uint32_t a[] = {x, y};
    if (i >= sizeof a / sizeof a[0]) return fallback;
    a[i] = z;
    return a[read];
}

int main(void) {
    const uint32_t words[] = {0, 1, 7, 255, 65536, 0x80000000, UINT32_MAX - 1, UINT32_MAX};
    const size_t indices[] = {0, 1, 2, 3, UINT32_MAX, 1ULL << 32, (1ULL << 32) + 1, 1ULL << 63, SIZE_MAX};
    const size_t n = sizeof words / sizeof words[0];
    unsigned hits = 0, misses = 0, mismatches = 0;
    for (size_t a = 0; a < n; ++a)
    for (size_t b = 0; b < n; ++b)
    for (size_t c = 0; c < n; ++c)
    for (size_t k = 0; k < sizeof indices / sizeof indices[0]; ++k) {
        uint32_t x = words[a], y = words[b], z = words[c];
        size_t i = indices[k];
        mismatches += guarded_write(x, y, z, i) != reference(x, y, z, i, i, 7);
        mismatches += guarded_write_rev(x, y, z, i) != reference(y, x, z, i, i, UINT32_MAX - 1);
        mismatches += guarded_write_first(x, y, z, i) != reference(y, x, z, i, 0, 7);
        mismatches += guarded_write_second(x, y, z, i) != reference(y, x, z, i, 1, UINT32_MAX - 1);
        if (i < 2) hits += 4;
        else misses += 4;
    }
    printf("guarded_words_write hits=%u misses=%u mismatches=%u\n", hits, misses, mismatches);
    return mismatches != 0;
}
