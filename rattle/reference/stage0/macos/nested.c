#include <stdint.h>
#include <stdio.h>

extern uint8_t nested_byte(uint8_t x, uint32_t y, uint64_t z);
extern uint32_t nested_word(uint8_t x, uint32_t y, uint64_t z);
extern uint64_t nested_wide(uint8_t x, uint32_t y, uint64_t z);

int main(void) {
    const uint8_t bytes[] = {0, 1, 13, 127, 128, 255};
    const uint32_t words[] = {0, 1, 0x12345678, 0x7fffffff, 0x80000000, UINT32_MAX};
    const uint64_t wide[] = {
        0, 1, 0xabcdef0123456789ULL, 0x100000000ULL, INT64_MAX, 0x8000000000000000ULL, UINT64_MAX
    };
    unsigned triples = 0, byte_errors = 0, word_errors = 0, wide_errors = 0;
    for (size_t i = 0; i < sizeof bytes / sizeof *bytes; ++i) {
        for (size_t j = 0; j < sizeof words / sizeof *words; ++j) {
            for (size_t k = 0; k < sizeof wide / sizeof *wide; ++k) {
                const struct {
                    uint8_t a;
                    struct { uint32_t b; uint64_t c; } inner;
                } ref = {bytes[i], {words[j], wide[k]}};
                byte_errors += nested_byte(bytes[i], words[j], wide[k]) != ref.a;
                word_errors += nested_word(bytes[i], words[j], wide[k]) != ref.inner.b;
                wide_errors += nested_wide(bytes[i], words[j], wide[k]) != ref.inner.c;
                ++triples;
            }
        }
    }
    printf("nested triples=%u calls=%u mismatches(u8,u32,u64)=%u,%u,%u\n",
           triples, 3 * triples, byte_errors, word_errors, wide_errors);
    return byte_errors || word_errors || wide_errors;
}
