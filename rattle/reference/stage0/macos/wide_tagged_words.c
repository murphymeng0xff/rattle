#include <stdint.h>
#include <stdio.h>

typedef uint32_t Read(uint32_t, uint32_t);
extern Read words_zero, words_small, words_above_byte, words_above_word, words_max;
extern Read tag_zero, tag_small, tag_above_byte, tag_above_word, tag_max;
extern uint32_t words_extra(uint32_t, uint32_t, uint32_t, uint8_t);
extern uint32_t tag_extra(uint32_t, uint32_t, uint32_t, uint8_t);
typedef uint32_t ReadWide(uint32_t, uint32_t, uint64_t);
extern ReadWide words_unused0, words_unused1, tag_unused0, tag_unused1;
extern ReadWide words_arg0, words_arg1, tag_arg0, tag_arg1;

struct WordsFirst { uint32_t words[2]; uint64_t tag; };
struct TagFirst { uint64_t tag; uint32_t words[2]; };

int main(void) {
    static const uint64_t tags[] = {0, 1, UINT64_C(1) << 32, UINT64_C(1) << 63,
                                    UINT64_C(0x89abcdef01234567), UINT64_MAX};
    static const uint32_t inputs[] = {0, 1, 255, 256, 0x7fffffff, 0x80000000, 0x89abcdef, UINT32_MAX};
    static const struct {
        uint64_t tag;
        Read *words_first, *tag_first;
        unsigned words_index, tag_index;
    } cases[] = {
        {0, words_zero, tag_zero, 0, 1},
        {7, words_small, tag_small, 1, 0},
        {256, words_above_byte, tag_above_byte, 0, 1},
        {UINT64_C(4294967296), words_above_word, tag_above_word, 1, 0},
        {UINT64_MAX, words_max, tag_max, 0, 1},
    };
    unsigned pairs = 0, calls = 0, mismatches = 0;
    for (size_t i = 0; i < sizeof inputs / sizeof *inputs; ++i) {
        for (size_t j = 0; j < sizeof inputs / sizeof *inputs; ++j) {
            uint32_t x = inputs[i], y = inputs[j];
            ++pairs;
            for (size_t k = 0; k < sizeof cases / sizeof *cases; ++k) {
                struct WordsFirst a = {{x, y}, cases[k].tag};
                struct TagFirst b = {cases[k].tag, {y, x}};
                mismatches += cases[k].words_first(x, y) != a.words[cases[k].words_index];
                mismatches += cases[k].tag_first(x, y) != b.words[cases[k].tag_index];
                calls += 2;
            }
            struct WordsFirst a = {{x, y}, UINT64_C(4294967296)};
            struct TagFirst b = {UINT64_C(4294967296), {y, x}};
            mismatches += words_extra(x, y, ~x, i & 1) != a.words[0];
            mismatches += tag_extra(x, y, ~x, j & 1) != b.words[1];
            calls += 2;
            for (size_t k = 0; k < sizeof tags / sizeof *tags; ++k) {
                uint64_t tag = tags[k];
                struct WordsFirst c = {{x, y}, tag};
                struct TagFirst d = {tag, {y, x}};
                mismatches += words_unused0(x, y, tag) != a.words[0];
                mismatches += words_unused1(x, y, tag) != a.words[1];
                mismatches += tag_unused0(x, y, tag) != b.words[0];
                mismatches += tag_unused1(x, y, tag) != b.words[1];
                mismatches += words_arg0(x, y, tag) != c.words[0];
                mismatches += words_arg1(x, y, tag) != c.words[1];
                mismatches += tag_arg0(x, y, tag) != d.words[0];
                mismatches += tag_arg1(x, y, tag) != d.words[1];
                calls += 8;
            }
        }
    }
    printf("wide_tagged_words pairs=%u calls=%u mismatches=%u\n", pairs, calls, mismatches);
    return mismatches != 0;
}
