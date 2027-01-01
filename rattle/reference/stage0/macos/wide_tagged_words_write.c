#include <stdint.h>
#include <stdio.h>

typedef uint32_t update(uint32_t, uint32_t, uint32_t);
extern update words00, words01, words10, words11, tag00, tag01, tag10, tag11;
typedef uint32_t update_arg(uint32_t, uint32_t, uint32_t, uint64_t);
extern update_arg words_arg00, words_arg01, words_arg10, words_arg11;
extern update_arg tag_arg00, tag_arg01, tag_arg10, tag_arg11;

int main(void) {
    static update *const words[2][2] = {{words00, words01}, {words10, words11}};
    static update *const tags[2][2] = {{tag00, tag01}, {tag10, tag11}};
    static update_arg *const words_arg[2][2] = {{words_arg00, words_arg01}, {words_arg10, words_arg11}};
    static update_arg *const tags_arg[2][2] = {{tag_arg00, tag_arg01}, {tag_arg10, tag_arg11}};
    static const uint64_t values[] = {0, 7, UINT32_MAX, UINT64_C(1) << 32, UINT64_C(1) << 63, UINT64_MAX};
    static const uint32_t inputs[] = {0, 1, 255, 256, 0x12345678, 0x7fffffff, 0x80000000, UINT32_MAX};
    const unsigned count = sizeof inputs / sizeof inputs[0];
    unsigned triples = 0, calls = 0, mismatches = 0;
    for (unsigned i = 0; i < count; ++i)
    for (unsigned j = 0; j < count; ++j)
    for (unsigned k = 0; k < count; ++k) {
        uint32_t x = inputs[i], y = inputs[j], z = inputs[k];
        ++triples;
        for (unsigned w = 0; w < 2; ++w)
        for (unsigned r = 0; r < 2; ++r) {
            uint64_t tag = r ? UINT64_MAX : UINT64_C(4294967296);
            struct { uint32_t words[2]; uint64_t tag; } a = {{x, y}, tag};
            struct { uint64_t tag; uint32_t words[2]; } b = {tag, {x, y}};
            a.words[w] = z;
            b.words[w] = z;
            mismatches += words[w][r](x, y, z) != a.words[r];
            mismatches += tags[w][r](x, y, z) != b.words[r];
            calls += 2;
            for (unsigned n = 0; n < sizeof values / sizeof values[0]; ++n) {
                struct { uint32_t words[2]; uint64_t tag; } c = {{x, y}, values[n]};
                struct { uint64_t tag; uint32_t words[2]; } d = {values[n], {x, y}};
                c.words[w] = z;
                d.words[w] = z;
                mismatches += words_arg[w][r](x, y, z, c.tag) != c.words[r];
                mismatches += tags_arg[w][r](x, y, z, d.tag) != d.words[r];
                calls += 2;
            }
        }
    }
    printf("wide_tagged_words_write triples=%u calls=%u mismatches=%u\n", triples, calls, mismatches);
    return mismatches != 0;
}
