#include <stdint.h>
#include <stdio.h>

typedef uint32_t update(uint32_t, uint32_t, uint32_t, uint8_t);
extern update field_conditional00, field_conditional01, field_conditional10, field_conditional11;

int main(void) {
    struct M { uint32_t words[2]; };
    update *const functions[2][2] = {{field_conditional00, field_conditional01},
                                     {field_conditional10, field_conditional11}};
    const uint32_t values[] = {0, 1, 0xff, 0x12345678, 0x7fffffff, 0x80000000, 0xdeadbeef, UINT32_MAX};
    const uint8_t flags[] = {0, 1, 2, 255};
    const unsigned count = sizeof values / sizeof values[0];
    unsigned triples = 0, calls = 0, mismatches = 0;
    for (unsigned i = 0; i < count; ++i)
        for (unsigned j = 0; j < count; ++j)
            for (unsigned k = 0; k < count; ++k) {
                ++triples;
                for (unsigned f = 0; f < sizeof flags / sizeof flags[0]; ++f)
                    for (unsigned w = 0; w < 2; ++w) {
                        struct M m = {{values[i], values[j]}};
                        if (flags[f] == 1) m.words[w] = values[k];
                        for (unsigned r = 0; r < 2; ++r) {
                            ++calls;
                            mismatches += functions[w][r](values[i], values[j], values[k], flags[f]) != m.words[r];
                        }
                    }
            }
    printf("word_field_conditional triples=%u calls=%u mismatches=%u\n", triples, calls, mismatches);
    return mismatches != 0;
}
