#ifndef RATTLE_EDUCATION_H
#define RATTLE_EDUCATION_H

#include <stdint.h>

uint8_t education(uint8_t app, uint8_t purpose);

#ifdef NATIVE_REPLAY
uint8_t replay_matches(uint64_t session, uint64_t number,
                       uint64_t incoming_session, uint64_t incoming_number);
#endif

#endif
