#include <stdint.h>
#include <stdio.h>

extern uint8_t decision(uint8_t id);

int main(void) {
    int id = getchar();
    if (id == EOF || getchar() != EOF || ferror(stdin)) {
        return 3;
    }
    return decision((uint8_t)id);
}
