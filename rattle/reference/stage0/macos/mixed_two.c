#include <stdint.h>
#include <stdio.h>

extern uint32_t two_word(uint8_t, uint32_t, uint64_t, uint32_t, uint64_t);
extern uint64_t two_wide(uint8_t, uint32_t, uint64_t, uint32_t, uint64_t);
extern uint8_t two_byte(uint8_t, uint32_t, uint64_t, uint32_t, uint64_t);

struct Mixed { uint8_t a; uint32_t b; uint64_t c; };

int main(void) {
    const uint32_t words[] = {0, 1, 0x80000000, 0x12345678, UINT32_MAX};
    const uint64_t wides[] = {0, 1, UINT64_C(1) << 63, UINT64_C(0xabcdef0112345678), UINT64_MAX};
    unsigned cases = 0, both = 0, a = 0, b = 0, c = 0;
    for (unsigned x = 0; x <= UINT8_MAX; ++x)
    for (unsigned y = 0; y < 5; ++y)
    for (unsigned z = 0; z < 5; ++z)
    for (unsigned i = 0; i < 5; ++i)
    for (unsigned j = 0; j < 5; ++j) {
        struct Mixed ref = {x, words[y], wides[z]};
        ref.b = words[i];
        ref.c = wides[j];
        ++cases;
        both += ref.b != words[y] && ref.c != wides[z];
        a += two_byte(x, words[y], wides[z], words[i], wides[j]) != ref.a;
        b += two_word(x, words[y], wides[z], words[i], wides[j]) != ref.b;
        c += two_wide(x, words[y], wides[z], words[i], wides[j]) != ref.c;
    }
    printf("mixed_two cases=%u both_changed=%u calls=%u mismatches(u8,u32,u64)=%u,%u,%u\n",
           cases, both, 3 * cases, a, b, c);
    return a || b || c;
}
