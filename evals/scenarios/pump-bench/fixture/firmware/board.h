#ifndef BOARD_H
#define BOARD_H

#include <stdbool.h>
#include <stdint.h>

struct dose {
    uint32_t microlitres;
    uint32_t rate; /* microlitres per minute */
};

void board_init(void);
bool board_receive(struct dose *dose);
void board_step(void);
void board_wait(uint32_t microseconds);
void board_done(void);

#endif
