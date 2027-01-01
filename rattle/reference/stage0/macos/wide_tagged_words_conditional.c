#include <stdint.h>
#include <stdio.h>

struct WordsFirst { uint32_t words[2]; uint64_t tag; };
struct TagFirst { uint64_t tag; uint32_t words[2]; };
typedef uint32_t update(uint32_t, uint32_t, uint32_t, uint8_t);
extern update words00, words01, words10, words11, tag00, tag01, tag10, tag11;
typedef uint32_t update_arg(uint32_t, uint32_t, uint32_t, uint8_t, uint64_t);
extern update_arg words00_arg, words01_arg, words10_arg, words11_arg;
extern update_arg tag00_arg, tag01_arg, tag10_arg, tag11_arg;
typedef uint64_t read_tag(uint32_t, uint32_t, uint32_t, uint8_t, uint64_t);
extern read_tag words0_tag, words1_tag, tag0_tag, tag1_tag;

int main(void) {
    update *const words[2][2] = {{words00, words01}, {words10, words11}};
    update *const tag[2][2] = {{tag00, tag01}, {tag10, tag11}};
    update_arg *const words_arg[2][2] = {{words00_arg, words01_arg}, {words10_arg, words11_arg}};
    update_arg *const tag_arg[2][2] = {{tag00_arg, tag01_arg}, {tag10_arg, tag11_arg}};
    read_tag *const words_tag[2] = {words0_tag, words1_tag};
    read_tag *const tag_tag[2] = {tag0_tag, tag1_tag};
    const uint64_t runtime[] = {0, 1, 256, UINT64_C(1) << 32, UINT64_C(1) << 63, UINT64_MAX};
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
                            for (unsigned n = 0; n < sizeof runtime / sizeof runtime[0]; ++n) {
                                struct WordsFirst c = {{x, y}, runtime[n]};
                                struct TagFirst d = {runtime[n], {y, x}};
                                if (flags[f] == 1) {
                                    c.words[w] = z;
                                    d.words[w] = z;
                                }
                                mismatches += words_arg[w][r](x, y, z, flags[f], c.tag) != c.words[r];
                                mismatches += tag_arg[w][r](x, y, z, flags[f], d.tag) != d.words[r];
                                calls += 2;
                                if (r == 0) {
                                    mismatches += words_tag[w](x, y, z, flags[f], runtime[n]) != c.tag;
                                    mismatches += tag_tag[w](x, y, z, flags[f], runtime[n]) != d.tag;
                                    calls += 2;
                                }
                            }
                        }
            }
    printf("wide_tagged_words_conditional triples=%u calls=%u mismatches=%u\n", triples, calls, mismatches);
    return mismatches != 0;
}
