#define NATIVE_APPROVAL 1
#define NATIVE_GRADE 1
#define NATIVE_REPLAY 1
#include "education.h"
#include <stdio.h>

#define CHECK(call, expected) do {                                           \
    int actual = (call);                                                     \
    if (actual != (expected)) {                                              \
        fprintf(stderr, "%s: expected %d, got %d\n", #call, expected, actual); \
        return 1;                                                            \
    }                                                                        \
} while (0)

int main(void) {
    CHECK(education(7, 1), 0);
    CHECK(education(7, 2), 1);

    const uint64_t high = UINT64_C(1) << 63;
    CHECK(replay_matches(high | 3, 5, high | 3, 5), 1);
    CHECK(replay_matches(high | 3, 5, 3, 5), 0);
    CHECK(replay_matches(3, 5, 3, high | 5), 0);

    CHECK(approval_permit(1, 1, 1), 1);
    CHECK(approval_permit(1, 0, 1), 0);
    CHECK(approval_permit(2, 1, 1), 0);
    CHECK(approval_grade_permit(1, 1, 1, 1), 1);
    CHECK(approval_grade_permit(1, 1, 1, 0), 0);
    CHECK(approval_grade_permit(1, 1, 1, 255), 0);

    puts("education smoke: PASS");
    return 0;
}
