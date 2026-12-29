#include <stdint.h>
#include <stdio.h>

extern uint32_t field_first(uint32_t, uint32_t);
extern uint32_t field_last(uint32_t, uint32_t);
extern uint32_t literal_field_first(uintptr_t);
extern uint32_t literal_field_last(uintptr_t);

struct M { uint32_t words[2]; };

int main(void) {
    const uint32_t values[] = {0, 1, 0x7fffffff, 0x80000000, 0x80000001,
                               0x55555555, 0xaaaaaaaa, UINT32_MAX};
    const size_t count = sizeof values / sizeof values[0];
    const struct M literal = {{0x80000001, UINT32_MAX}};
    unsigned pairs = 0, mismatches = 0;
    for (size_t i = 0; i < count; ++i) {
        for (size_t j = 0; j < count; ++j) {
            const struct M m = {{values[i], values[j]}};
            const uintptr_t unused = ((uintptr_t)values[i] << 32) | values[j];
            mismatches += field_first(values[i], values[j]) != m.words[0];
            mismatches += field_last(values[i], values[j]) != m.words[1];
            mismatches += literal_field_first(unused) != literal.words[0];
            mismatches += literal_field_last(unused) != literal.words[1];
            ++pairs;
        }
    }
    printf("word_field pairs=%u calls=%u mismatches=%u\n", pairs, 4 * pairs, mismatches);
    return mismatches != 0;
}
