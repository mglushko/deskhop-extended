/*
 * This file is part of DeskHop (https://github.com/hrvach/deskhop).
 * Copyright (c) 2025 Hrvoje Cavrak
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, version 3.
 *
 * See the file LICENSE for the full license text.
 *
 **===================================================== *
 * ==========  Keyboard LED Output Indicator  ========== *
 * ===================================================== *
 *
 * If you are willing to give up on using the keyboard LEDs for their original purpose,
 * you can use them as a convenient way to indicate which output is selected.
 *
 * KBD_LED_AS_INDICATOR set to 0 will use the keyboard LEDs as normal.
 * KBD_LED_AS_INDICATOR set to 1 will use the Caps Lock LED as indicator.
 *
 * */

#define KBD_LED_AS_INDICATOR 0

/**===================================================== *
 * ==============  Status LED Timeout  ================= *
 * ===================================================== *
 *
 * The on-board LED is lit on whichever board is the active output. If it is somewhere
 * you would rather not have a light at night, it can be told to go dark on its own.
 * This covers the on-board LED only - the caps lock indicator above, if you use it,
 * keeps showing the output.
 *
 * LED_OFF_MODE: LED_ALWAYS_ON            - lit for as long as this board is the output
 *               LED_OFF_WHEN_IDLE        - goes dark once this computer has had no input
 *                                          for LED_OFF_SEC, comes back on the next
 *                                          keypress or mouse move
 *               LED_OFF_AFTER_SWITCH     - lit for LED_SWITCH_SEC after this board
 *                                          becomes the output, then dark until the next
 *                                          switch, whatever you type in between
 *               LED_OFF_IDLE_AND_SWITCH  - both, each on its own timer: either one keeps
 *                                          the light on, so it goes dark once the
 *                                          computer has been quiet for LED_OFF_SEC and
 *                                          the switch is older than LED_SWITCH_SEC
 *               LED_STATUS_ONLY          - dark, but still blinks when a device is plugged
 *                                          in, a shortcut is used or firmware is copied
 *               LED_DISABLED             - never lit. The keyboard's own LEDs still blink
 *
 * LED_OFF_SEC, LED_SWITCH_SEC: [0-4200] seconds. 0 means never - a rule set to it keeps
 * the LED lit for good.
 *
 * Config mode is exempt from all but LED_DISABLED: its once-a-second blink is the only sign
 * the device is in it.
 *
 * */

#define LED_OFF_MODE   LED_ALWAYS_ON
#define LED_OFF_SEC    30
#define LED_SWITCH_SEC 10

/**===================================================== *
 * ==========  Cross-device firmware upgrade  ========== *
 * ===================================================== *
 *
 * DeskHop can copy firmware from one board to the other over the UART link
 * (e.g. when you flash board A and it propagates the update to board B).
 *
 * If you never use this and want to harden the device against a compromised
 * board triggering the other into BOOTSEL / a firmware copy, set this to 1.
 * It is a compile-time setting, so it cannot be changed at runtime via a
 * packet or memory corruption.
 *
 * DISABLE_FW_UPGRADE set to 0 keeps cross-device firmware upgrade enabled.
 * DISABLE_FW_UPGRADE set to 1 disables it entirely.
 *
 * */

#define DISABLE_FW_UPGRADE 0

/**===================================================== *
 * ===========  Hotkey for output switching  =========== *
 * ===================================================== *
 *
 * Everyone is different, I prefer to use caps lock because I HATE SHOUTING :)
 * You might prefer something else. Pick something from the list found at:
 *
 * https://github.com/hathach/tinyusb/blob/master/src/class/hid/hid.h
 *
 * defined as HID_KEY_<something>
 *
 * In addition, there is an optional modifier you can use for the hotkey
 * switching. Currently, it's set to LEFT CTRL, you can change it by
 * redefining HOTKEY_MODIFIER here from KEYBOARD_MODIFIER_LEFTCTRL to something
 * else (check file referenced below) or HID_KEY_NONE.
 *
 * If you do not want to use a key for switching outputs, you may be tempted
 * to select HID_KEY_NONE here as well; don't do that! That code appears in many
 * HID messages and the result will be a non-functional keyboard. Instead, choose
 * a key that is unlikely to ever appear on a keyboard that you will use.
 * HID_KEY_F24 is probably a good choice as keyboards with 24 function keys
 * are rare.
 *
 * On this build there is no need to reach for F24: press Off against Switch output
 * on the config page and the shortcut stops working, so the key it was built with
 * behaves normally again. Nothing here has to be rebuilt.
 *
 * */

#define HOTKEY_MODIFIER  KEYBOARD_MODIFIER_LEFTCTRL
#define HOTKEY_TOGGLE    HID_KEY_CAPS_LOCK

/**================================================== *
 * ==============  Mouse Speed Factor  ============== *
 * ================================================== *
 *
 * This affects how fast the mouse moves.
 *
 * MOUSE_SPEED_A_FACTOR_X: [1-128], mouse moves at this speed in X direction
 * MOUSE_SPEED_A_FACTOR_Y: [1-128], mouse moves at this speed in Y direction
 *
 * JUMP_THRESHOLD: [0-32768], sets the "force" you need to use to drag the
 * mouse to another screen, 0 meaning no force needed at all, and ~500 some force
 * needed, ~1000 no accidental jumps, you need to really mean it.
 *
 * This is now configurable per-screen.
 *
 * ENABLE_ACCELERATION: [0-1], disables or enables mouse acceleration.
 *
 * */

/* Output A values, default is for the most common ~ 16:9 ratio screen */
#define MOUSE_SPEED_A_FACTOR_X 16
#define MOUSE_SPEED_A_FACTOR_Y 28

/* Output B values, default is for the most common ~ 16:9 ratio screen */
#define MOUSE_SPEED_B_FACTOR_X 16
#define MOUSE_SPEED_B_FACTOR_Y 28

#define JUMP_THRESHOLD 0

/* Mouse acceleration */
#define ENABLE_ACCELERATION 1

/**================================================== *
 * ===========  Edge Double-Tap to Switch  ========= *
 * ================================================== *
 *
 * When enabled, switching to the other computer (actual output) requires
 * you to "double tap" the screen edge: push the cursor against the edge,
 * pull away, then push against it again within a short time window. This
 * helps prevent accidental switches. It only affects switches between
 * physical outputs - virtual desktop switching is unaffected.
 *
 * SWITCH_DOUBLE_TAP_ENABLE: [0, 1] - 1 enables the double-tap requirement
 * SWITCH_DOUBLE_TAP_MS: [0-2000] - max milliseconds allowed between the two taps
 * SWITCH_DOUBLE_TAP_MARGIN: [0-32767] - how far (in screen coordinates) the
 *   cursor must be pulled back from the edge before pressing against it again
 *   counts as a second tap. Smaller = re-tap registers sooner. The full screen
 *   width is 32767, so e.g. 1000 is roughly 3% of the screen.
 *
 * */

#define SWITCH_DOUBLE_TAP_ENABLE 0
#define SWITCH_DOUBLE_TAP_MS 300
#define SWITCH_DOUBLE_TAP_MARGIN 1000

/**================================================== *
 * ==================  Wrap Around ================== *
 * ================================================== *
 *
 * If enabled, pushing the mouse past the outer edge of your outermost screen
 * (the one facing away from the other computer) takes it to the far edge of
 * the other computer's outermost screen, so you can keep going in the same
 * direction. Works with multiple screens per output, using the same Mac and
 * Windows workarounds. JUMP_THRESHOLD and the edge double-tap apply to this
 * jump too.
 *
 * WRAP_AROUND: [0, 1] - 1 means the outer edges lead to the other computer
 *                       0 means the mouse stops at the outer edges
 *
 * */

#define WRAP_AROUND 0

/**================================================== *
 * ================  Uniform Speed  ================= *
 * ================================================== *
 *
 * Move the pointer the same number of pixels per count on every screen, worked out from
 * each screen's resolution, instead of the share of a screen the MOUSE_SPEED factors
 * give, which moves it faster on a smaller screen. It is also what lets the board follow
 * the pointer on a Windows computer's extra screens, where Windows moves it: leave
 * Windows' own pointer speed at its default, 10 of 20, and Enhance pointer precision off.
 *
 * UNIFORM_SPEED: [0, 1] - 1 means the same speed on every screen
 *                         0 means the MOUSE_SPEED factors above
 *
 * POINTER_SPEED: [10-1000], pixels per count in percent. 100 is one pixel per count,
 *                which is how fast Windows moves its own pointer by default.
 *
 * SCREEN_WIDTH, SCREEN_HEIGHT: the resolution every screen starts out with. Each one's
 *                              own is set on the config page.
 *
 * */

#define UNIFORM_SPEED 0
#define POINTER_SPEED 100
#define SCREEN_WIDTH  1920
#define SCREEN_HEIGHT 1080

/**================================================== *
 * ==============  Screensaver Config  ============== *
 * ================================================== *
 *
 * While this feature is called 'screensaver', it's not actually a
 * screensaver :) Really it's a way to ensure that some sort of mouse
 * activity will be sent to one (or both) outputs when the user has
 * not interacted with that output. This can be used to stop a
 * screensaver or screenlock from activating on the attached computer,
 * or to just watch the mouse pointer bouncing around!
 *
 * When the mode is active on an output, the pointer will jump around
 * the screen like a bouncing-ball in a Pong game (however no click
 * events will be generated, of course).
 *
 * This mode is activated by 'idle time' on a per-output basis; if the
 * mode is enabled for output B, and output B doesn't have any
 * activity for (at least) the specified idle time, then the mode will
 * be activated and will continue until the inactivity time reaches
 * the maximum (if one has been specified). This allows you to stop a
 * screensaver/screenlock from activating while you are still at your
 * desk (but just interacting with the other computer attached to
 * Deskhop), but let it activate if you leave your desk for an
 * extended period of time.
 *
 * Additionally, this mode can be automatically disabled if the output
 * is the currently-active output.
 *
 * If you only set the ENABLED options below, and leave the rest of
 * the defaults in place, then the screensaver mode will activate
 * after 4 minutes (240 seconds) of inactivity, will continue forever,
 * but will only activate on an output that is not currently
 * active.
 *
 * */

/**================================================== *
 *
 * SCREENSAVER_{A|B}_MODE: DISABLED
 *                         PONG
 *                         JITTER
 *
 * */

#define SCREENSAVER_A_MODE DISABLED
#define SCREENSAVER_B_MODE DISABLED

/**================================================== *
 *
 * SCREENSAVER_{A|B}_IDLE_TIME_SEC: Number of seconds that an output
 * must be inactive before the screensaver mode will be activated.
 *
 * */

#define SCREENSAVER_A_IDLE_TIME_SEC 240
#define SCREENSAVER_B_IDLE_TIME_SEC 240

/**================================================== *
 *
 * SCREENSAVER_{A|B}_MAX_TIME_SEC: Number of seconds that the screensaver
 * will run on an output before being deactivated. 0 for indefinitely.
 *
 * */

#define SCREENSAVER_A_MAX_TIME_SEC 0
#define SCREENSAVER_B_MAX_TIME_SEC 0

/**================================================== *
 *
 * SCREENSAVER_{A|B}_ONLY_IF_INACTIVE: [0 or 1] 1 means the
 * screensaver will activate only if the output is inactive.
 *
 * */

#define SCREENSAVER_A_ONLY_IF_INACTIVE 0
#define SCREENSAVER_B_ONLY_IF_INACTIVE 0

/**================================================== *
 * ================  Output OS Config =============== *
 * ================================================== *
 *
 * Defines OS an output connects to. You will need to worry about this only if you have
 * multiple desktops and one of your outputs is MacOS or Windows.
 *
 * Available options: LINUX, MACOS, WINDOWS, OTHER (check main.h for details)
 *
 * OUTPUT_A_OS: OS for output A
 * OUTPUT_B_OS: OS for output B
 *
 * */

#define OUTPUT_A_OS MACOS
#define OUTPUT_B_OS LINUX


/**================================================== *
 * =================  Enforce Ports ================= *
 * ================================================== *
 *
 * If enabled, fixes some device incompatibilities by
 * enforcing keyboard has to be in port A and mouse in port B.
 *
 * ENFORCE_PORTS: [0, 1] - 1 means keyboard has to plug in A and mouse in B
 *                         0 means no such layout is enforced
 *
 * */

#define ENFORCE_PORTS 0


/**================================================== *
 * =============  Enforce Boot Protocol ============= *
 * ================================================== *
 *
 * If enabled, fixes some device incompatibilities by
 * enforcing the boot protocol (which is simpler to parse
 * and with less variation)
 *
 * ENFORCE_KEYBOARD_BOOT_PROTOCOL: [0, 1] - 1 means keyboard will forcefully use
 *                                          the boot protocol
 *                                        - 0 means no such thing is enforced
 *
 * */

#define ENFORCE_KEYBOARD_BOOT_PROTOCOL 0
