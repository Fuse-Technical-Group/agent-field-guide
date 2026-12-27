CC = arm-none-eabi-gcc
CFLAGS = -mcpu=cortex-m4 -mthumb -Os -Wall -Wextra -ffreestanding
OBJECTS = main.o pump.o board.o

pump.elf: $(OBJECTS)
	$(CC) $(CFLAGS) -nostartfiles -T nrf52832.ld -o $@ $^

%.o: %.c board.h pump.h
	$(CC) $(CFLAGS) -c -o $@ $<

clean:
	rm -f $(OBJECTS) pump.elf

.PHONY: clean
