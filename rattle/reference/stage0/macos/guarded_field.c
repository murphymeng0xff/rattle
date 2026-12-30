#include <stdint.h>
#include <stdio.h>

extern uint32_t guarded_field(uint32_t, uint32_t, size_t);
extern uint32_t guarded_field_reverse(uint32_t, uint32_t, size_t);

struct M { uint32_t words[2]; };

int main(void) {
    _Static_assert(sizeof(size_t) == 8, "requires 64-bit indices");
    const uint32_t words[] = {0, 1, 7, 0x7fffffff, 0x80000000, 0xabcdef01, UINT32_MAX - 1, UINT32_MAX};
    const size_t indices[] = {0, 1, 2, 3, UINT32_MAX, UINT64_C(1) << 32,
                              (UINT64_C(1) << 32) + 1, UINT64_C(1) << 63, SIZE_MAX};
    unsigned hits = 0, misses = 0, mismatches = 0;
    for (size_t x = 0; x < sizeof words / sizeof *words; ++x) {
        for (size_t y = 0; y < sizeof words / sizeof *words; ++y) {
            const struct M a = {{words[x], words[y]}}, b = {{words[y], words[x]}};
            for (size_t k = 0; k < sizeof indices / sizeof *indices; ++k) {
                size_t i = indices[k];
                mismatches += guarded_field(words[x], words[y], i) != (i < 2 ? a.words[i] : 7);
                mismatches += guarded_field_reverse(words[x], words[y], i) != (i < 2 ? b.words[i] : UINT32_MAX - 1);
                if (i < 2) hits += 2;
                else misses += 2;
            }
        }
    }
    printf("guarded_field hits=%u misses=%u mismatches=%u\n", hits, misses, mismatches);
    return mismatches != 0;
}
