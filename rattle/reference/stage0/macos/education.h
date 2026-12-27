#ifndef RATTLE_EDUCATION_H
#define RATTLE_EDUCATION_H

#include <stdint.h>

uint8_t education(uint8_t app, uint8_t purpose);

#ifdef NATIVE_APPROVAL
uint8_t approval_permit(uint8_t approved, uint8_t current_match, uint8_t policy_allowed);
#endif

#ifdef NATIVE_GRADE
uint8_t approval_grade_permit(uint8_t approved, uint8_t current_match,
                              uint8_t policy_allowed, uint8_t grade_suitable);
#endif

#ifdef NATIVE_REPLAY
uint8_t replay_matches(uint64_t session, uint64_t number,
                       uint64_t incoming_session, uint64_t incoming_number);
#endif

#endif
