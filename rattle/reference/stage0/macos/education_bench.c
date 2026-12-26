#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <time.h>

static uint8_t apps[65536], purposes[65536];
extern uint8_t education(uint8_t, uint8_t);
#ifdef CHECK_INDEX
extern uint8_t education_index(uint8_t, uint8_t);
#define comparison education_index
#define CHECK_ONLY
#else
extern uint8_t education_c(uint8_t, uint8_t);
#define comparison education_c
#endif
#ifndef CHECK_ONLY
typedef uint8_t (*policy)(uint8_t, uint8_t);
static policy volatile selected;
static volatile uint64_t sink;

static uint64_t now(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC_RAW, &t)) __builtin_trap();
    return (uint64_t)t.tv_sec * 1000000000 + (uint64_t)t.tv_nsec;
}

/* The identical runner loads the volatile function pointer once per batch.
 * Every call is indirect; results escape through a volatile checksum. */
__attribute__((noinline)) static uint64_t batch(policy fn, unsigned rounds) {
    selected = fn;
    policy call = selected;
    uint64_t sum = 0;
    for (unsigned r = 0; r < rounds; ++r)
        for (unsigned i = 0; i < 65536; ++i)
            sum += call(apps[i], purposes[i]);
    sink = sum;
    return sum;
}
#endif

int main(void) {
    unsigned mismatches = 0;
    uint64_t histogram[5] = {0};
    for (unsigned i = 0; i < 65536; ++i) {
        apps[i] = (uint8_t)(i >> 8);
        purposes[i] = (uint8_t)i;
        uint8_t actual = education(apps[i], purposes[i]);
        uint8_t expected = comparison(apps[i], purposes[i]);
        if (actual != expected) ++mismatches;
        if (actual < 5) ++histogram[actual];
    }
    printf("pairs=65536 mismatches=%u histogram=%" PRIu64 ",%" PRIu64
           ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 "\n", mismatches,
           histogram[0], histogram[1], histogram[2], histogram[3], histogram[4]);
    if (mismatches) return 1;
#ifdef CHECK_ONLY
    return 0;
#else
    if (batch(education, 16) != batch(education_c, 16)) return 2;
    for (unsigned sample = 0; sample < 12; ++sample) {
        for (unsigned position = 0; position < 2; ++position) {
            unsigned c = (sample + position) & 1;
            uint64_t start = now();
            uint64_t sum = batch(c ? education_c : education, 256);
            uint64_t elapsed = now() - start;
            if (sum != UINT64_C(131576) * 256) return 3;
            printf("sample=%u position=%u policy=%s calls=16777216 ns=%" PRIu64
                   " ns_per_call=%.6f checksum=%" PRIu64 "\n", sample,
                   position, c ? "C" : "Rattle", elapsed,
                   (double)elapsed / 16777216, sum);
        }
    }
    return sink == 0;
#endif
}
