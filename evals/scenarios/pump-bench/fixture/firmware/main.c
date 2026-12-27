#include "board.h"
#include "pump.h"

int main(void)
{
    struct dose dose;

    board_init();
    for (;;) {
        if (!board_receive(&dose))
            continue;
        uint32_t wait = pump_interval(dose.rate);
        for (uint32_t left = pump_steps(dose.microlitres); left && wait; left--) {
            board_step();
            board_wait(wait);
        }
        board_done();
    }
}
