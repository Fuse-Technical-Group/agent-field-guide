#ifndef PUMP_H
#define PUMP_H

#include <stdint.h>

/* Steps the motor needs to move this many microlitres. */
uint32_t pump_steps(uint32_t microlitres);

/* Time between two steps, in microseconds, at a rate in microlitres per minute. */
uint32_t pump_interval(uint32_t rate);

#endif
