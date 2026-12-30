#include <stdint.h>
#include <stdio.h>

typedef uint32_t update(uint32_t, uint32_t, uint32_t);
extern update write00, write01, write10, write11;

int main(void) {
    update *const functions[2][2] = {{write00, write01}, {write10, write11}};
    const uint32_t values[] = {0, 1, 0xff, 0x12345678, 0x7fffffff, 0x80000000, 0xdeadbeef, UINT32_MAX};
    const unsigned count = sizeof values / sizeof values[0];
    unsigned triples = 0, calls = 0, mismatches = 0;
    for (unsigned i = 0; i < count; ++i)
        for (unsigned j = 0; j < count; ++j)
            for (unsigned k = 0; k < count; ++k) {
                ++triples;
                for (unsigned w = 0; w < 2; ++w) {
                    uint32_t a[2] = {values[i], values[j]};
                    a[w] = values[k];
                    for (unsigned r = 0; r < 2; ++r) {
                        ++calls;
                        mismatches += functions[w][r](values[i], values[j], values[k]) != a[r];
                    }
                }
            }
    printf("words_write triples=%u calls=%u mismatches=%u\n", triples, calls, mismatches);
    return mismatches != 0;
}
