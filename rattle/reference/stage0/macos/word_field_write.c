#include <stdint.h>
#include <stdio.h>

struct M { uint32_t words[2]; };
typedef uint32_t update(uint32_t, uint32_t, uint32_t);
extern update field00, field01, field10, field11;

int main(void) {
    update *const functions[2][2] = {{field00, field01}, {field10, field11}};
    const uint32_t values[] = {0, 1, 0xff, 0x12345678, 0x7fffffff, 0x80000000, 0xdeadbeef, UINT32_MAX};
    const unsigned count = sizeof values / sizeof values[0];
    unsigned triples = 0, calls = 0, mismatches = 0;
    for (unsigned i = 0; i < count; ++i)
        for (unsigned j = 0; j < count; ++j)
            for (unsigned k = 0; k < count; ++k) {
                ++triples;
                for (unsigned w = 0; w < 2; ++w) {
                    struct M m = {{values[i], values[j]}};
                    m.words[w] = values[k];
                    for (unsigned r = 0; r < 2; ++r) {
                        ++calls;
                        mismatches += functions[w][r](values[i], values[j], values[k]) != m.words[r];
                    }
                }
            }
    printf("word_field_write triples=%u calls=%u mismatches=%u\n", triples, calls, mismatches);
    return mismatches != 0;
}
