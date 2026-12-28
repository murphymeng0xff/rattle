#include <stdint.h>
#include <stdio.h>

extern uint32_t nested_write_word(uint8_t, uint32_t, uint64_t, uint32_t);
extern uint64_t nested_write_wide(uint8_t, uint32_t, uint64_t, uint32_t);

struct Inner { uint32_t b; uint64_t c; };
struct Outer { uint8_t a; struct Inner inner; };

#define COUNT(a) (sizeof(a) / sizeof((a)[0]))

int main(void) {
    const uint8_t bytes[] = {0, 0x80, UINT8_MAX};
    const uint32_t words[] = {0, 1, 0x12345678, 0x7fffffff, 0x80000000, UINT32_MAX};
    const uint64_t wide[] = {0, 1, 0x123456789abcdef0, UINT64_C(1) << 63, UINT64_MAX};
    unsigned cases = 0, changed = 0, word_errors = 0, wide_errors = 0;
    for (size_t i = 0; i < COUNT(bytes); ++i)
        for (size_t j = 0; j < COUNT(words); ++j)
            for (size_t k = 0; k < COUNT(wide); ++k)
                for (size_t n = 0; n < COUNT(words); ++n) {
                    struct Outer ref = {bytes[i], {words[j], wide[k]}};
                    changed += ref.inner.b != words[n];
                    ref.inner.b = words[n];
                    word_errors += nested_write_word(bytes[i], words[j], wide[k], words[n]) != ref.inner.b;
                    wide_errors += nested_write_wide(bytes[i], words[j], wide[k], words[n]) != ref.inner.c;
                    ++cases;
                }
    printf("nested_write cases=%u changed=%u calls=%u mismatches(u32,u64)=%u,%u\n",
           cases, changed, 2 * cases, word_errors, wide_errors);
    return word_errors || wide_errors;
}
