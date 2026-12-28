#include <stdint.h>
#include <stdio.h>

extern uint8_t conditional_byte(uint8_t, uint32_t, uint64_t, uint32_t, uint8_t);
extern uint32_t conditional_word(uint8_t, uint32_t, uint64_t, uint32_t, uint8_t);
extern uint64_t conditional_wide(uint8_t, uint32_t, uint64_t, uint32_t, uint8_t);

struct mixed { uint8_t a; uint32_t b; uint64_t c; };

static const uint8_t bytes[] = {0, 1, 127, 128, 255};
static const uint32_t words[] = {0, 1, 0x7fffffff, 0x80000000, 0xabcdef01, UINT32_MAX};
static const uint64_t wide[] = {0, 1, 0x100000000, INT64_MAX, UINT64_C(1) << 63, UINT64_MAX};
#define COUNT(a) (sizeof(a) / sizeof((a)[0]))

int main(void) {
    unsigned cases = 0, taken = 0, a = 0, b = 0, c = 0;
    for (unsigned flag = 0; flag <= UINT8_MAX; ++flag)
    for (size_t i = 0; i < COUNT(bytes); ++i)
    for (size_t j = 0; j < COUNT(words); ++j)
    for (size_t k = 0; k < COUNT(wide); ++k)
    for (size_t n = 0; n < COUNT(words); ++n) {
        uint8_t x = bytes[i];
        uint32_t y = words[j], next = words[n];
        uint64_t z = wide[k];
        struct mixed ref = {x, y, z};
        if (flag == 1) {
            ref.b = next;
            ++taken;
        }
        a += conditional_byte(x, y, z, next, flag) != ref.a;
        b += conditional_word(x, y, z, next, flag) != ref.b;
        c += conditional_wide(x, y, z, next, flag) != ref.c;
        ++cases;
    }
    printf("mixed_conditional taken=%u skipped=%u calls=%u mismatches(u8,u32,u64)=%u,%u,%u\n",
           taken, cases - taken, 3 * cases, a, b, c);
    return a || b || c;
}
