#include <stdint.h>
#include <stdio.h>

extern uint8_t mixed_byte(uint8_t x, uint32_t y, uint64_t z);
extern uint32_t mixed_word(uint8_t x, uint32_t y, uint64_t z);
extern uint64_t mixed_wide(uint8_t x, uint32_t y, uint64_t z);

int main(void) {
    const uint32_t words[] = {
        0, 1, 255, 256, 65535, 65536, 0x7fffffff, 0x80000000,
        0x12345678, 0xa5a55a5a, UINT32_MAX - 1, UINT32_MAX
    };
    const uint64_t wide[] = {
        0, 1, 255, 256, UINT32_MAX, 0x100000000ULL, 0x100000001ULL,
        INT64_MAX, 0x8000000000000000ULL, 0x0123456789abcdefULL, 0xfedcba9876543210ULL,
        UINT64_MAX - 1, UINT64_MAX
    };
    unsigned triples = 0, byte_errors = 0, word_errors = 0, wide_errors = 0;
    for (unsigned x = 0; x <= UINT8_MAX; ++x) {
        for (size_t j = 0; j < sizeof words / sizeof *words; ++j) {
            for (size_t k = 0; k < sizeof wide / sizeof *wide; ++k) {
                const struct { uint8_t a; uint32_t b; uint64_t c; } ref = {x, words[j], wide[k]};
                byte_errors += mixed_byte(x, words[j], wide[k]) != ref.a;
                word_errors += mixed_word(x, words[j], wide[k]) != ref.b;
                wide_errors += mixed_wide(x, words[j], wide[k]) != ref.c;
                ++triples;
            }
        }
    }
    printf("mixed triples=%u calls=%u mismatches(u8,u32,u64)=%u,%u,%u\n",
           triples, 3 * triples, byte_errors, word_errors, wide_errors);
    return byte_errors || word_errors || wide_errors;
}
