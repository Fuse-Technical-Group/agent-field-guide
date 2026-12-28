#include "pump.h"

#define STEPS_PER_TURN 3200u
#define MICROLITRES_PER_TURN 480u
#define MICROSECONDS_PER_MINUTE 60000000u

uint32_t pump_steps(uint32_t microlitres)
{
    return (uint32_t)((uint64_t)microlitres * STEPS_PER_TURN / MICROLITRES_PER_TURN);
}

uint32_t pump_interval(uint32_t rate)
{
    uint32_t steps = pump_steps(rate);
    return steps ? MICROSECONDS_PER_MINUTE / steps : 0;
}
