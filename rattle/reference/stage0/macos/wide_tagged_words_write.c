#include <stdint.h>
#include <stdio.h>

typedef uint32_t update(uint32_t, uint32_t, uint32_t);
extern update words00, words01, words10, words11, tag00, tag01, tag10, tag11;

int main(void) {
    static update *const words[2][2] = {{words00, words01}, {words10, words11}};
    static update *const tags[2][2] = {{tag00, tag01}, {tag10, tag11}};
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
        }
    }
    printf("wide_tagged_words_write triples=%u calls=%u mismatches=%u\n", triples, calls, mismatches);
    return mismatches != 0;
}
