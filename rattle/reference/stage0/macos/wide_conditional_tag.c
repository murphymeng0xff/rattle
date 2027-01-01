#include <stdint.h>
#include <stdio.h>

struct WordsFirst { uint32_t words[2]; uint64_t tag; };
struct TagFirst { uint64_t tag; uint32_t words[2]; };
typedef uint64_t read_tag(uint32_t, uint32_t, uint32_t, uint8_t);
extern read_tag wordsfirst00, wordsfirst01, wordsfirst02, wordsfirst03, wordsfirst04;
extern read_tag wordsfirst10, wordsfirst11, wordsfirst12, wordsfirst13, wordsfirst14;
extern read_tag tagfirst00, tagfirst01, tagfirst02, tagfirst03, tagfirst04;
extern read_tag tagfirst10, tagfirst11, tagfirst12, tagfirst13, tagfirst14;

int main(void) {
    read_tag *const words[2][5] = {{wordsfirst00, wordsfirst01, wordsfirst02, wordsfirst03, wordsfirst04},
                                  {wordsfirst10, wordsfirst11, wordsfirst12, wordsfirst13, wordsfirst14}};
    read_tag *const tag[2][5] = {{tagfirst00, tagfirst01, tagfirst02, tagfirst03, tagfirst04},
                                {tagfirst10, tagfirst11, tagfirst12, tagfirst13, tagfirst14}};
    const uint32_t values[] = {0, 1, 0xff, 0x12345678, 0x7fffffff, 0x80000000, 0xdeadbeef, UINT32_MAX};
    const uint8_t flags[] = {0, 1, 2, 255};
    const uint64_t tags[] = {0, 7, 256, UINT64_C(4294967296), UINT64_MAX};
    const unsigned count = sizeof values / sizeof values[0];
    unsigned triples = 0, calls = 0, mismatches = 0;
    for (unsigned i = 0; i < count; ++i)
        for (unsigned j = 0; j < count; ++j)
            for (unsigned k = 0; k < count; ++k) {
                const uint32_t x = values[i], y = values[j], z = values[k];
                ++triples;
                for (unsigned f = 0; f < sizeof flags / sizeof flags[0]; ++f)
                    for (unsigned w = 0; w < 2; ++w)
                        for (unsigned t = 0; t < sizeof tags / sizeof tags[0]; ++t) {
                            struct WordsFirst a = {{x, y}, tags[t]};
                            struct TagFirst b = {tags[t], {x, y}};
                            if (flags[f] == 1) {
                                a.words[w] = z;
                                b.words[w] = z;
                            }
                            mismatches += words[w][t](x, y, z, flags[f]) != a.tag;
                            mismatches += tag[w][t](x, y, z, flags[f]) != b.tag;
                            calls += 2;
                        }
            }
    printf("wide_conditional_tag triples=%u calls=%u mismatches=%u\n", triples, calls, mismatches);
    return mismatches != 0;
}
