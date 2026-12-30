#include <stdint.h>
#include <stdio.h>

extern uint32_t pre_guard_words_first(uint32_t, uint32_t, size_t);
extern uint32_t pre_guard_tag_first(uint32_t, uint32_t, size_t);

int main(void) {
    _Static_assert(sizeof(size_t) == 8, "requires 64-bit indices");
    const uint32_t words[] = {0, 1, 7, 0x7fffffff, 0x80000000, 0xabcdef01, UINT32_MAX - 1, UINT32_MAX};
    const size_t indices[] = {0, 1, 2, 3, UINT32_MAX, UINT64_C(1) << 32,
                              (UINT64_C(1) << 32) + 1, UINT64_C(1) << 63, SIZE_MAX};
    unsigned hits = 0, misses = 0, mismatches = 0;
    for (size_t a = 0; a < sizeof words / sizeof *words; ++a) {
        for (size_t b = 0; b < sizeof words / sizeof *words; ++b) {
            uint32_t x = words[a], y = words[b];
            for (size_t k = 0; k < sizeof indices / sizeof *indices; ++k) {
                size_t i = indices[k];
                mismatches += pre_guard_words_first(x, y, i) != (i == 0 ? x : i == 1 ? y : 7);
                mismatches += pre_guard_tag_first(x, y, i) != (i == 0 ? y : i == 1 ? x : UINT32_MAX - 1);
                if (i < 2) hits += 2;
                else misses += 2;
            }
        }
    }
    printf("pre_guard_tagged_words hits=%u misses=%u mismatches=%u\n", hits, misses, mismatches);
    return mismatches != 0;
}
