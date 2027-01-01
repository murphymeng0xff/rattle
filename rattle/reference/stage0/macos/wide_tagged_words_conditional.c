#include <stdint.h>
#include <stdio.h>

struct WordsFirst { uint32_t words[2]; uint64_t tag; };
struct TagFirst { uint64_t tag; uint32_t words[2]; };
typedef uint32_t update(uint32_t, uint32_t, uint32_t, uint8_t);
extern update words00, words01, words10, words11, tag00, tag01, tag10, tag11;

int main(void) {
    update *const words[2][2] = {{words00, words01}, {words10, words11}};
    update *const tag[2][2] = {{tag00, tag01}, {tag10, tag11}};
    const uint32_t values[] = {0, 1, 0xff, 0x12345678, 0x7fffffff, 0x80000000, 0xdeadbeef, UINT32_MAX};
    const uint8_t flags[] = {0, 1, 2, 255};
    const uint64_t tags[] = {UINT64_C(4294967296), UINT64_MAX};
    const unsigned count = sizeof values / sizeof values[0];
    unsigned triples = 0, calls = 0, mismatches = 0;
    for (unsigned i = 0; i < count; ++i)
        for (unsigned j = 0; j < count; ++j)
            for (unsigned k = 0; k < count; ++k) {
                const uint32_t x = values[i], y = values[j], z = values[k];
                ++triples;
                for (unsigned f = 0; f < sizeof flags / sizeof flags[0]; ++f)
                    for (unsigned w = 0; w < 2; ++w)
                        for (unsigned r = 0; r < 2; ++r) {
                            struct WordsFirst a = {{x, y}, tags[r]};
                            struct TagFirst b = {tags[r], {y, x}};
                            if (flags[f] == 1) {
                                a.words[w] = z;
                                b.words[w] = z;
                            }
                            mismatches += words[w][r](x, y, z, flags[f]) != a.words[r];
                            mismatches += tag[w][r](x, y, z, flags[f]) != b.words[r];
                            calls += 2;
                        }
            }
    printf("wide_tagged_words_conditional triples=%u calls=%u mismatches=%u\n", triples, calls, mismatches);
    return mismatches != 0;
}
