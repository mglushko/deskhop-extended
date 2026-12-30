/*
 * This file is part of DeskHop (https://github.com/hrvach/deskhop).
 * Copyright (c) 2025 Hrvoje Cavrak
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, version 3.
 *
 * See the file LICENSE for the full license text.
 */
#pragma once

#include <stdint.h>
#include "flash.h"
#include "packet.h"
#include "screen.h"

typedef void (*action_handler_t)();

typedef struct { // Maps message type -> message handler function
    enum packet_type_e type;
    action_handler_t handler;
} uart_handler_t;

typedef struct {
    uint8_t modifier;                 // Which modifier is pressed
    uint8_t keys[KEYS_IN_USB_REPORT]; // Which keys need to be pressed
    uint8_t key_count;                // How many keys are pressed
    action_handler_t action_handler;  // What to execute when the key combination is detected
    bool pass_to_os;                  // True if we are to pass the key to the OS too
    bool acknowledge;                 // True if we are to notify the user about registering keypress
    bool disabled;                    // True if this one is turned off and answers nothing
} hotkey_combo_t;

typedef struct TU_ATTR_PACKED {
    uint8_t buttons;
    int16_t x;
    int16_t y;
    int8_t wheel;
    int8_t pan;
    uint8_t mode;
} mouse_report_t;

typedef struct {
    uint8_t tip_pressure;
    uint8_t buttons; // Digitizer buttons
    uint16_t x;      // X coordinate (0-32767)
    uint16_t y;      // Y coordinate (0-32767)
} touch_report_t;

typedef struct {
    uint8_t instance;
    uint8_t report_id;
    uint8_t type;
    uint8_t len;
    uint8_t data[RAW_PACKET_LENGTH];
} hid_generic_pkt_t;

typedef enum { IDLE, READING_PACKET, PROCESSING_PACKET } receiver_state_t;

typedef struct {
    uint32_t address;         // Address we're sending to the other box
    uint32_t checksum;
    uint16_t version;
    bool byte_done;           // Has the byte been successfully transferred
    bool upgrade_in_progress; // True if firmware transfer from the other box is in progress
} fw_upgrade_state_t;

/* A screen's resolution, in the pixels its operating system moves the pointer by. */
typedef struct {
    uint16_t width;
    uint16_t height;
} screen_size_t;

typedef struct {
    uint32_t magic_header;
    uint32_t version;

    uint8_t force_mouse_boot_mode;
    uint8_t force_kbd_boot_protocol;

    uint8_t kbd_led_as_indicator;
    uint8_t hotkey_toggle;
    uint8_t enable_acceleration;

    uint8_t enforce_ports;
    uint16_t jump_threshold;

    /* Require a "double tap" against the screen edge before switching actual
       outputs (does not affect virtual desktop switching). */
    uint8_t switch_double_tap_enable;
    uint16_t switch_double_tap_ms;
    uint16_t switch_double_tap_margin;  // How far (screen coords) to pull back before re-tapping

    output_t output[NUM_SCREENS];

    uint8_t swap_columns;   /* Draw output B in the left-hand column of the config page */

    /* Status LED: when the on-board LED goes dark on the board that is the active
       output. The caps lock indicator, if it is standing in for it, is unaffected. */
    uint8_t led_off_mode;    /* led_off_mode_e */
    uint16_t led_off_sec;    /* Seconds of no input before it goes dark */
    uint16_t led_switch_sec; /* Seconds after a switch it stays lit for */

    /* One packed combo per entry in hotkeys[] (keyboard.c), in that order.
       See HOTKEY_PACK in keyboard.h for the layout. Zero means "keep the compiled-in
       default", which is what a config from before this field reads as. */
    uint32_t hotkey_cfg[NUM_HOTKEYS];

    /* Nothing pins the end of this struct any more: what is already in flash is a
       key-value page keyed by api_field_map (config_store.c), and a page from before
       that format is read as config_v9_t (config.h), which is frozen. Fields may be
       appended here; each one needs an api_field_map entry to be stored at all. */

    uint8_t wrap_around;    /* Past a screen's outer edge, cross to the other computer's far edge */

    /* Uniform speed: the pointer moves the same number of pixels per count on every screen,
       from each screen's resolution, instead of the share of a screen speed_x and speed_y
       give. pointer_speed is those pixels per count in percent. screen_size is kept apart
       from output_t because output_t is part of the frozen config_v9_t layout. */
    uint8_t uniform_speed;
    uint16_t pointer_speed;
    screen_size_t screen_size[NUM_SCREENS][MAX_SCREENS_PER_OUTPUT];

    /* If not set to zero, gaming mode should be active by default */
    uint8_t gaming_mode_default;
} config_t;


/*==============================================================================
 *  Device State
 *==============================================================================*/
typedef struct {
    uint8_t kbd_dev_addr; // Address of the Keyboard device
    uint8_t kbd_instance; // Keyboard instance (d'uh - isn't this a useless comment)

    uint8_t keyboard_leds_desired[NUM_SCREENS];  // Desired state of keyboard LEDs (index 0 = A, index 1 = B)
    uint8_t keyboard_leds_actual[NUM_SCREENS];   // Actual state of keyboard LEDs
    uint64_t last_activity[NUM_SCREENS]; // Timestamp of the last input activity (-||-)
    uint32_t core1_last_loop_pass;       // Timestamp of last core1 loop execution
    uint8_t active_output;               // Currently selected output (0 = A, 1 = B)
    uint8_t board_role;                  // Which board are we running on? (0 = A, 1 = B, etc.)

    hid_keyboard_report_t local_kbd_states[MAX_INTERFACES]; // Keys held on each interface
    hid_keyboard_report_t remote_kbd_state;              // Store combined remote keyboard state
    uint8_t max_kbd_idx;                                 // Store largest kbd_idx seen

    int16_t pointer_x; // Store and update the location of our mouse pointer
    int16_t pointer_y;
    int16_t left_at_x[NUM_SCREENS]; // Where the pointer was when each output was left
    int16_t left_at_y[NUM_SCREENS];

    /* Uniform speed moves the pointer in fractions of a pixel, and what does not add up to a
       whole one yet is carried into the next report rather than dropped: in pixels for what a
       Windows extra screen is sent, in screen coordinates for where the pointer is. */
    float uniform_rest_px[2];
    float uniform_rest_units[2];
    int16_t mouse_buttons; // Which buttons the output PC is being told are held down

    /* A mouse report carries the full button state of the device that sent it, so the
       one the host sees has to be the union across every device on both boards, the
       same problem combine_kbd_states solves for keyboards. Each interface keeps what
       it holds (hid_interface_t.mouse_buttons); these two are the halves of the union. */
    uint8_t local_mouse_buttons;  // Union over devices on this board, and what we last announced
    uint8_t remote_mouse_buttons; // Union over devices on the other board, as it last told us

    /* Edge "double tap" to switch actual outputs */
    uint64_t last_edge_tap_time;         // Timestamp of the last registered edge tap
    uint8_t last_edge_tap_direction;     // Direction of the last registered edge tap
    bool edge_in_contact;                // True while cursor is continuously pressed against the edge

    config_t config;       // Device configuration, loaded from flash or defaults used
    queue_t hid_queue_out; // Queue that stores outgoing hid messages
    queue_t kbd_queue;     // Queue that stores keyboard reports
    queue_t mouse_queue;   // Queue that stores mouse reports
    queue_t uart_tx_queue; // Queue that stores outgoing packets

    hid_interface_t iface[MAX_INTERFACES]; // Store info about HID interfaces
    uart_packet_t in_packet;

    /* DMA */
    uint32_t dma_ptr;             // Stores info about DMA ring buffer last checked position
    uint32_t dma_rx_channel;      // DMA RX channel we're using to receive
    uint32_t dma_control_channel; // DMA channel that controls the RX transfer channel
    uint32_t dma_tx_channel;      // DMA TX channel we're using to send

    /* Firmware */
    fw_upgrade_state_t fw;           // State of the firmware upgrader
    firmware_metadata_t _running_fw; // RAM copy of running fw metadata
    uint16_t other_fw_version;       // Version the other board reports in its heartbeat
    bool reboot_requested;           // If set, stop updating watchdog
    uint64_t config_mode_timer;      // Counts how long are we to remain in config mode

    uint8_t page_buffer[FLASH_PAGE_SIZE]; // For firmware-over-serial upgrades

    /* Connection status flags */
    bool tud_connected;      // True when TinyUSB device successfully connects
    bool keyboard_connected; // True when our keyboard is connected locally
    bool mouse_connected;    // True when our mouse is connected locally

    /* Feature flags */
    bool mouse_zoom;         // True when "mouse zoom" is enabled
    bool switch_lock;        // True when device is prevented from switching
    bool onboard_led_state;  // True when LED is ON
    bool relative_mouse;     // True when relative mouse mode is used
    bool gaming_mode;        // True when gaming mode is on (relative passthru + lock)
    bool gaming_mode_set_to; // The configured default gaming_mode was last set from
    bool config_mode_active; // True when config mode is active
    bool digitizer_active;   // True when digitizer Win/Mac workaround is active

    /* Status LED timeout */
    uint64_t last_switch_time; // When this board last became (or stopped being) the active output
    bool led_suppressed;       // True when the timeout has taken the indicator dark

    /* Onboard LED blinky (provide feedback when e.g. mouse connected) */
    int32_t  blinks_left;     // How many blink transitions are left
    uint32_t last_led_change; // Timestamp of the last time led state transitioned
} device_t;
/*==============================================================================*/


typedef struct {
    void (*exec)(device_t *state);
    uint64_t frequency;
    uint64_t next_run;
    bool *enabled;
} task_t;

enum os_type_e {
    LINUX   = 1,
    MACOS   = 2,
    WINDOWS = 3,
    ANDROID = 4,
    OTHER   = 255,
};

enum screen_pos_e {
    NONE   = 0,
    LEFT   = 1,
    RIGHT  = 2,
    MIDDLE = 3,
};

enum screensaver_mode_e {
    DISABLED   = 0,
    PONG       = 1,
    JITTER     = 2,
    MAX_SS_VAL = JITTER,
};

/* When the on-board LED stops showing which output is active. IDLE counts from the last
   input this board's computer saw, SWITCH counts from the moment it became the active
   output - so IDLE keeps the light on while you work, SWITCH shows it only briefly.
   BOTH runs the two on their own timers and goes dark only once neither has anything
   left to say. */
enum led_off_mode_e {
    LED_ALWAYS_ON          = 0,
    LED_OFF_WHEN_IDLE      = 1,
    LED_OFF_AFTER_SWITCH   = 2,
    LED_OFF_IDLE_AND_SWITCH = 3,
    LED_STATUS_ONLY        = 4,
    LED_DISABLED           = 5,
    MAX_LED_OFF_VAL        = LED_DISABLED,
};

extern const config_t default_config;
extern const config_t ADDR_CONFIG[];
extern const uint8_t ADDR_FW_METADATA[];
extern const uint8_t ADDR_FW_RUNNING[];
extern const uint8_t ADDR_FW_STAGING[];
extern const uint8_t ADDR_DISK_IMAGE[];
