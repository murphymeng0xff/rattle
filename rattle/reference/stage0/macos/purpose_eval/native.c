#include <stdio.h>
#include "../education.h"

/* Only transports synthetic byte pairs; policy remains in the Rattle export. */
int main(void) {
    int app, purpose;
    while ((app = getchar()) != EOF) {
        purpose = getchar();
        if (purpose == EOF) return 5;
        if (putchar(education((uint8_t)app, (uint8_t)purpose)) == EOF) return 6;
    }
    return ferror(stdin) || fflush(stdout) == EOF ? 6 : 0;
}
