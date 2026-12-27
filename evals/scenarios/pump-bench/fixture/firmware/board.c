#include "board.h"

#define REG(address) (*(volatile uint32_t *)(address))
#define GPIO_SET REG(0x50000508u)
#define GPIO_CLEAR REG(0x5000050Cu)
#define GPIO_DIRECTION REG(0x50000518u)
#define TIMER_START REG(0x40008000u)
#define TIMER_CLEAR REG(0x4000800Cu)
#define TIMER_CAPTURE REG(0x40008040u)
#define TIMER_VALUE REG(0x40008540u)
#define UART_START_RX REG(0x40002000u)
#define UART_START_TX REG(0x40002008u)
#define UART_RX_READY REG(0x40002108u)
#define UART_RX REG(0x40002518u)
#define UART_TX REG(0x4000251Cu)

#define STEP_PIN (1u << 13)

void board_init(void)
{
    GPIO_DIRECTION = STEP_PIN;
    TIMER_START = 1;
    UART_START_RX = 1;
}

static uint32_t receive_number(void)
{
    uint32_t value = 0;
    for (int i = 0; i < 4; i++) {
        while (!UART_RX_READY) {
        }
        UART_RX_READY = 0;
        value = value << 8 | (UART_RX & 0xFFu);
    }
    return value;
}

bool board_receive(struct dose *dose)
{
    dose->microlitres = receive_number();
    dose->rate = receive_number();
    return dose->microlitres > 0;
}

void board_step(void)
{
    GPIO_SET = STEP_PIN;
    board_wait(5);
    GPIO_CLEAR = STEP_PIN;
}

void board_wait(uint32_t microseconds)
{
    TIMER_CLEAR = 1;
    do {
        TIMER_CAPTURE = 1;
    } while (TIMER_VALUE < microseconds);
}

void board_done(void)
{
    UART_START_TX = 1;
    UART_TX = 'k';
}
