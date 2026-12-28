#include <stdint.h>
#include <stdio.h>

struct Inner { uint32_t b; uint64_t c; };
struct Outer { uint8_t a; struct Inner inner; };

extern uint32_t nested_conditional_word(uint8_t, uint32_t, uint64_t, uint32_t, uint8_t);
extern uint64_t nested_conditional_wide(uint8_t, uint32_t, uint64_t, uint32_t, uint8_t);

int main(void) {
    const uint32_t words[] = {0, 0x80000001, UINT32_MAX};
    const uint64_t wide[] = {0, UINT64_C(0xfedcba9876543210)};
    unsigned taken = 0, skipped = 0, bad_b = 0, bad_c = 0;
    for (unsigned flag = 0; flag <= UINT8_MAX; ++flag)
    for (unsigned i = 0; i < 3; ++i)
    for (unsigned j = 0; j < 3; ++j)
    for (unsigned k = 0; k < 2; ++k) {
        if (i == j) continue;
        uint8_t x = i;
        uint32_t y = words[i], next = words[j];
        uint64_t z = wide[k];
        struct Outer m = {x, {y, z}};
        if (flag == 1) {
            m.inner.b = next;
            ++taken;
        } else {
            ++skipped;
        }
        bad_b += nested_conditional_word(x, y, z, next, flag) != m.inner.b;
        bad_c += nested_conditional_wide(x, y, z, next, flag) != m.inner.c;
    }
    printf("nested_conditional taken=%u skipped=%u calls=%u mismatches(u32,u64)=%u,%u\n",
           taken, skipped, 2 * (taken + skipped), bad_b, bad_c);
    return bad_b || bad_c;
}
