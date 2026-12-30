#pragma once
/* Stand-in for the SDK's stdlib. Only the clock, which keyboard.c stamps activity with, and
   the pin led.c drives. */

#include <stdbool.h>
#include <stdint.h>

uint64_t time_us_64(void);
uint32_t time_us_32(void);

void gpio_put(unsigned int gpio, bool value);
bool gpio_get(unsigned int gpio);
