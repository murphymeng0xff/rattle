#include <stdint.h>
#include <stdio.h>

extern uint32_t bound_words_first_0(uint32_t, uint32_t);
extern uint32_t bound_words_first_1(uint32_t, uint32_t);
extern uint32_t bound_tag_first_0(uint32_t, uint32_t);
extern uint32_t bound_tag_first_1(uint32_t, uint32_t);

struct WordsFirst { uint32_t words[2]; uint8_t tag; };
struct TagFirst { uint8_t tag; uint32_t words[2]; };

int main(void) {
    const uint32_t values[] = {0, 1, 0x7fffffff, 0x80000000, 0x80000001,
                               0x55555555, 0xaaaaaaaa, UINT32_MAX};
    const size_t count = sizeof values / sizeof values[0];
    unsigned pairs = 0, mismatches = 0;
    for (size_t i = 0; i < count; ++i) {
        for (size_t j = 0; j < count; ++j) {
            const uint32_t x = values[i], y = values[j];
            const struct WordsFirst a = {{x, y}, 7}, b = {{x, y}, 255};
            const struct TagFirst c = {0, {y, x}}, d = {7, {y, x}};
            mismatches += bound_words_first_0(x, y) != a.words[0];
            mismatches += bound_words_first_1(x, y) != b.words[1];
            mismatches += bound_tag_first_0(x, y) != c.words[0];
            mismatches += bound_tag_first_1(x, y) != d.words[1];
            ++pairs;
        }
    }
    printf("bound_tagged_words pairs=%u calls=%u mismatches=%u\n", pairs, 4 * pairs, mismatches);
    return mismatches != 0;
}
