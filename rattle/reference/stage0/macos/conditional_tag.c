#include <stdint.h>
#include <stdio.h>

struct words_first { uint32_t words[2]; uint8_t tag; };
struct tag_first { uint8_t tag; uint32_t words[2]; };

typedef uint8_t probe(uint32_t, uint32_t, uint32_t, uint8_t);
extern probe words0_0, words0_7, words0_255, words1_0, words1_7, words1_255;
extern probe tag0_0, tag0_7, tag0_255, tag1_0, tag1_7, tag1_255;

static probe *const words_first[2][3] = {{words0_0, words0_7, words0_255}, {words1_0, words1_7, words1_255}};
static probe *const tag_first[2][3] = {{tag0_0, tag0_7, tag0_255}, {tag1_0, tag1_7, tag1_255}};

int main(void) {
    const uint32_t inputs[] = {0, 1, 7, 255, 256, 0x7fffffff, 0x80000000, UINT32_MAX};
    const uint8_t tags[] = {0, 7, 255}, flags[] = {0, 1, 2, 255};
    unsigned triples = 0, calls = 0, mismatches = 0;
    for (unsigned i = 0; i < 8; ++i)
    for (unsigned j = 0; j < 8; ++j)
    for (unsigned k = 0; k < 8; ++k) {
        uint32_t x = inputs[i], y = inputs[j], z = inputs[k];
        ++triples;
        for (unsigned w = 0; w < 2; ++w)
        for (unsigned t = 0; t < 3; ++t)
        for (unsigned f = 0; f < 4; ++f) {
            struct words_first a = {{x, y}, tags[t]};
            struct tag_first b = {tags[t], {x, y}};
            if (flags[f] == 1) {
                a.words[w] = z;
                b.words[w] = z;
            }
            mismatches += words_first[w][t](x, y, z, flags[f]) != a.tag;
            mismatches += tag_first[w][t](x, y, z, flags[f]) != b.tag;
            calls += 2;
        }
    }
    printf("conditional_tag triples=%u calls=%u mismatches=%u\n", triples, calls, mismatches);
    return mismatches != 0;
}
