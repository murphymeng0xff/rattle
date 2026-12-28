#include <stdint.h>
#include <stdio.h>

extern uint32_t updated(uint8_t, uint32_t, uint64_t, uint32_t);
extern uint8_t kept_byte(uint8_t, uint32_t, uint64_t, uint32_t);
extern uint64_t kept_wide(uint8_t, uint32_t, uint64_t, uint32_t);
extern uint8_t byte_after_byte(uint8_t, uint32_t, uint64_t, uint8_t);
extern uint32_t word_after_byte(uint8_t, uint32_t, uint64_t, uint8_t);
extern uint64_t wide_after_byte(uint8_t, uint32_t, uint64_t, uint8_t);
extern uint8_t byte_after_wide(uint8_t, uint32_t, uint64_t, uint64_t);
extern uint32_t word_after_wide(uint8_t, uint32_t, uint64_t, uint64_t);
extern uint64_t wide_after_wide(uint8_t, uint32_t, uint64_t, uint64_t);

struct mixed { uint8_t a; uint32_t b; uint64_t c; };
struct counts { unsigned cases, changed, a, b, c; };

static int report(const char *field, struct counts n) {
    printf("mixed_write %s cases=%u changed=%u calls=%u mismatches(u8,u32,u64)=%u,%u,%u\n",
           field, n.cases, n.changed, n.cases * 3, n.a, n.b, n.c);
    return n.a || n.b || n.c;
}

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

    const uint8_t bytes[] = {0, 1, 0x55, INT8_MAX, 0x80, UINT8_MAX};
    const uint64_t tails[] = {0, 1, UINT32_MAX, UINT64_C(1) << 32,
                              UINT64_C(0x123456789abcdef0), INT64_MAX, UINT64_C(1) << 63, UINT64_MAX};
    struct counts first = {0}, last = {0};
    for (size_t i = 0; i < sizeof bytes / sizeof *bytes; ++i)
        for (size_t j = 0; j < sizeof words / sizeof *words; ++j)
            for (size_t k = 0; k < sizeof tails / sizeof *tails; ++k) {
                uint8_t x = bytes[i];
                uint32_t y = words[j];
                uint64_t z = tails[k];
                for (size_t t = 0; t < sizeof bytes / sizeof *bytes; ++t) {
                    struct mixed ref = {x, y, z};
                    ref.a = bytes[t];
                    ++first.cases;
                    first.changed += ref.a != x;
                    first.a += byte_after_byte(x, y, z, bytes[t]) != ref.a;
                    first.b += word_after_byte(x, y, z, bytes[t]) != ref.b;
                    first.c += wide_after_byte(x, y, z, bytes[t]) != ref.c;
                }
                for (size_t t = 0; t < sizeof tails / sizeof *tails; ++t) {
                    struct mixed ref = {x, y, z};
                    ref.c = tails[t];
                    ++last.cases;
                    last.changed += ref.c != z;
                    last.a += byte_after_wide(x, y, z, tails[t]) != ref.a;
                    last.b += word_after_wide(x, y, z, tails[t]) != ref.b;
                    last.c += wide_after_wide(x, y, z, tails[t]) != ref.c;
                }
            }
    int failed = a || b || c;
    failed |= report("u8", first);
    failed |= report("u64", last);
    return failed;
}
