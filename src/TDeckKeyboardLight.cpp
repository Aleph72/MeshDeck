#include "configuration.h"
#include "gps/RTC.h"
#include <Preferences.h>
#include <Wire.h>

// The T-Deck keyboard controller owns Alt+B. Apply policy only when the
// display state or mode changes, including an explicit OFF on entering idle.
static constexpr uint8_t nightKeyboardBrightness = 140;
enum DisplayMode : uint8_t { Day, Night, Auto };
static int displayMode = -1;
static uint8_t nightStart = 21, nightEnd = 7;
static bool autoChecked = false, autoNight = false;
static uint32_t lastAutoCheck = 0;
static int lastScreenActive = -1, lastBrightness = -1;

extern "C" uint8_t tdeck_display_mode()
{
    if (displayMode < 0) {
        Preferences prefs;
        displayMode = Day;
        if (prefs.begin("tdeckkbl", true)) {
            // Read the earlier Day/Night preference when the new mode is absent.
            displayMode = prefs.getUChar("mode", prefs.getBool("night", false) ? Night : Day);
            if (displayMode > Auto)
                displayMode = Day;
            const uint16_t schedule = prefs.getUShort("hours", (21 << 8) | 7);
            if ((schedule >> 8) < 24 && (schedule & 0xff) < 24) {
                nightStart = schedule >> 8;
                nightEnd = schedule & 0xff;
            }
        }
    }
    return displayMode;
}

extern "C" bool tdeck_display_night()
{
    const uint8_t mode = tdeck_display_mode();
    if (mode != Auto)
        return mode == Night;

    const uint32_t now = millis();
    if (!autoChecked || now - lastAutoCheck >= 1000) {
        const uint32_t local = getValidTime(RTCQualityDevice, true);
        const uint8_t hour = (local / 3600) % 24;
        autoNight = local != 0 && nightStart != nightEnd &&
                    (nightStart < nightEnd ? hour >= nightStart && hour < nightEnd
                                           : hour >= nightStart || hour < nightEnd);
        lastAutoCheck = now;
        autoChecked = true;
    }
    return autoNight;
}

extern "C" bool tdeck_display_set_mode(uint8_t mode)
{
    if (mode > Auto)
        return false;
    if (mode == tdeck_display_mode())
        return true;
    Preferences prefs;
    if (!prefs.begin("tdeckkbl", false) || prefs.putUChar("mode", mode) != 1)
        return false;
    displayMode = mode;
    autoChecked = false;
    lastScreenActive = -1;
    return true;
}

extern "C" uint8_t tdeck_display_hour(bool start)
{
    tdeck_display_mode();
    return start ? nightStart : nightEnd;
}

extern "C" bool tdeck_display_set_hour(bool start, uint8_t hour)
{
    if (hour >= 24)
        return false;
    tdeck_display_mode();
    if (hour == (start ? nightStart : nightEnd))
        return true;
    const uint8_t from = start ? hour : nightStart;
    const uint8_t until = start ? nightEnd : hour;
    Preferences prefs;
    if (!prefs.begin("tdeckkbl", false) || prefs.putUShort("hours", (uint16_t(from) << 8) | until) != 2)
        return false;
    nightStart = from;
    nightEnd = until;
    autoChecked = false;
    return true;
}

extern "C" void tdeck_kbdlight_screen(bool screenActive)
{
    const uint8_t brightness = screenActive && tdeck_display_night() ? nightKeyboardBrightness : 0;
    if (lastScreenActive == static_cast<int>(screenActive) && lastBrightness == brightness)
        return;
    lastScreenActive = screenActive;
    lastBrightness = brightness;
    Wire.beginTransmission(TDECK_KB_ADDR);
    Wire.write(0x01); // LILYGO_KB_BRIGHTNESS_CMD
    Wire.write(brightness);
    const uint8_t result = Wire.endTransmission();
    LOG_INFO("kbdlight: brightness=%u i2c_rc=%u", (unsigned)brightness, (unsigned)result);
}
