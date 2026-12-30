/* Exercises the status LED modes in src/led.c off-device: the pin and the clock are plain
 * variables here, and the tasks are called the way the main loop does. */

#include "main.h"

#include <stdio.h>

device_t global_state;

static bool pin;
static uint64_t now_us;
static uint8_t kbd_leds;
static int failures = 0;

uint64_t time_us_64(void) { return now_us; }
uint32_t time_us_32(void) { return (uint32_t)now_us; }
void gpio_put(unsigned int gpio, bool value) { (void)gpio; pin = value; }
bool gpio_get(unsigned int gpio) { (void)gpio; return pin; }
bool tuh_hid_set_report(uint8_t dev_addr, uint8_t idx, uint8_t report_id, uint8_t report_type,
                        void *report, uint16_t len) {
    (void)dev_addr; (void)idx; (void)report_id; (void)report_type; (void)len;
    kbd_leds = *(uint8_t *)report;
    return true;
}

static void check(const char *name, int ok) {
    printf("  %s  %s\n", ok ? "PASS" : "FAIL", name);
    if (!ok)
        failures++;
}

/* What the pin and the keyboard's LEDs did over this many milliseconds of main loop. */
typedef struct {
    int pin_rises;
    int kbd_rises;
    int lit_ms;
} seen_t;

static seen_t run(int ms) {
    seen_t seen = {0};

    for (int i = 0; i < ms; i++) {
        bool pin_was = pin, kbd_was = kbd_leds != 0;

        now_us += 1000;
        led_blinking_task(&global_state);
        led_timeout_task(&global_state);

        seen.pin_rises += pin && !pin_was;
        seen.kbd_rises += kbd_leds && !kbd_was;
        seen.lit_ms += pin;
    }

    return seen;
}

/* What set_active_output does with the LED. */
static void switch_to(uint8_t output) {
    global_state.active_output    = output;
    global_state.last_switch_time = now_us;
    global_state.led_suppressed   = false;
    restore_leds(&global_state);
}

static void start(uint8_t mode, bool config_mode) {
    memset(&global_state, 0, sizeof(global_state));
    global_state.config.led_off_mode   = mode;
    global_state.config.led_off_sec    = 5;
    global_state.config.led_switch_sec = 2;
    global_state.config_mode_active    = config_mode;
    global_state.keyboard_connected    = true;
    now_us                             = 100000000;
    pin                                = false;
    kbd_leds                           = 0;
    global_state.last_activity[BOARD_ROLE] = now_us;
    switch_to(BOARD_ROLE);
}

int main(void) {
    seen_t seen;

    printf("\n  the status LED modes\n\n");

    start(LED_ALWAYS_ON, false);
    check("always on is lit on the active output", run(60000).lit_ms == 60000);
    switch_to(!BOARD_ROLE);
    check("and dark on the other one", run(1000).lit_ms == 0);

    start(LED_OFF_WHEN_IDLE, false);
    seen = run(20000);
    check("when idle goes dark after its time", seen.lit_ms >= 4999 && seen.lit_ms <= 5001);

    start(LED_OFF_AFTER_SWITCH, false);
    seen = run(20000);
    check("after switching goes dark after its time", seen.lit_ms >= 1999 && seen.lit_ms <= 2001);

    start(LED_STATUS_ONLY, false);
    check("status only stays dark, right after a switch too", !pin && run(20000).lit_ms == 0);
    blink_led(&global_state);
    seen = run(2000);
    check("status only still blinks, twice as ever, and ends dark", seen.pin_rises == 2 && !pin);

    start(LED_STATUS_ONLY, true);
    blink_led(&global_state);
    seen = run(2000);
    check("and blinks in config mode, dark in between", seen.pin_rises == 2 && seen.lit_ms < 400);

    start(LED_DISABLED, false);
    check("disabled stays dark, right after a switch too", !pin && run(20000).lit_ms == 0);
    blink_led(&global_state);
    seen = run(2000);
    check("disabled does not blink", seen.lit_ms == 0);
    check("but the keyboard's LEDs do, and go back to what they were",
          seen.kbd_rises >= 2 && kbd_leds == 0);

    start(LED_DISABLED, true);
    blink_led(&global_state);
    toggle_led();
    check("disabled is dark in config mode and while firmware is copied",
          !pin && run(2000).lit_ms == 0);

    start(LED_ALWAYS_ON, true);
    run(1000);
    global_state.config.led_off_mode = LED_DISABLED;
    run(1000);
    check("picking disabled puts a lit LED out", !pin);
    global_state.config.led_off_mode = LED_ALWAYS_ON;
    run(1000);
    check("and picking always on lights it again", pin);

    printf("\n%s\n", failures ? "FAILURES" : "ALL PASS");
    return failures ? 1 : 0;
}
