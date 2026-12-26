#include <stdint.h>
#include <stdio.h>

extern uint8_t education(uint8_t app, uint8_t purpose);

int main(void) {
    int app = getchar();
    int purpose = getchar();
    if (app == EOF || purpose == EOF || getchar() != EOF || ferror(stdin)) {
        return 5;
    }
    return education((uint8_t)app, (uint8_t)purpose);
}
