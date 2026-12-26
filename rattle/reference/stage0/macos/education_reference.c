#include <stdint.h>

/* Independent specification; separate translation unit, no LTO. */
__attribute__((noinline)) uint8_t education_c(uint8_t app, uint8_t purpose) {
    if (app != 7) return 2;
    switch (purpose) {
    case 0: return 3;
    case 1: return 0;
    case 2: return 1;
    default: return 4;
    }
}
