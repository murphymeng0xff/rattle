#include <stdint.h>
#include <stdio.h>

extern uint32_t updated(uint8_t, uint32_t, uint64_t, uint32_t);
extern uint8_t kept_byte(uint8_t, uint32_t, uint64_t, uint32_t);
extern uint64_t kept_wide(uint8_t, uint32_t, uint64_t, uint32_t);

int main(void) {
    const uint32_t words[] = {0, 1, INT32_MAX, 0x80000000, UINT32_MAX};
    const uint64_t wide[] = {0, 1, UINT64_C(0x123456789abcdef0), INT64_MAX,
                             UINT64_C(1) << 63, UINT64_MAX};
    unsigned cases = 0, a = 0, b = 0, c = 0;
    for (unsigned x = 0; x <= UINT8_MAX; ++x)
        for (size_t i = 0; i < sizeof words / sizeof *words; ++i)
            for (size_t j = 0; j < sizeof words / sizeof *words; ++j)
                for (size_t k = 0; k < sizeof wide / sizeof *wide; ++k) {
                    ++cases;
                    a += kept_byte(x, words[i], wide[k], words[j]) != x;
                    b += updated(x, words[i], wide[k], words[j]) != words[j];
                    c += kept_wide(x, words[i], wide[k], words[j]) != wide[k];
                }
    printf("mixed_write cases=%u calls=%u mismatches(u8,u32,u64)=%u,%u,%u\n",
           cases, cases * 3, a, b, c);
    return a || b || c;
}
