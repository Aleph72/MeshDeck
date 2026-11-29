#pragma once

#include "graphics/DeviceGUI.h"
#include "graphics/LVGL/LVGLGraphics.h"
#include <cstdint>

#define H_NORM_PX(h_scr_percent) ((int16_t)((screenWidth / 100.0) * (h_scr_percent)))
#define V_NORM_PX(v_scr_percent) ((int16_t)((screenHeight / 100.0) * (v_scr_percent)))

typedef lv_display_t LVGLDisplay;
typedef lv_indev_t LVGLTouch;

class DisplayDriver
{
  public:
    DisplayDriver(uint16_t width, uint16_t height);
    virtual void init(DeviceGUI *gui);
    virtual bool calibrate(uint16_t parameters[8]) { return false; }
#if defined(T_DECK) && !defined(CUSTOM_TOUCH_DRIVER)
    enum class TouchCalibration { Running, Complete, TimedOut, Invalid };
    virtual bool beginTouchCalibration() { return false; }
    virtual TouchCalibration takeTouchCalibration(uint16_t (&parameters)[8]) { return TouchCalibration::Invalid; }

    static bool validTouchCalibration(const uint16_t (&points)[8])
    {
        // Raw corners are ordered TL, BL, TR, BR. Require a convex quadrilateral
        // with meaningful area at each corner before passing it to the affine solver.
        constexpr unsigned next[] = {1, 3, 0, 2};
        bool positive = false;
        for (unsigned i = 0; i < 4; ++i) {
            const unsigned j = next[i], k = next[j];
            const int32_t dx1 = int32_t(points[2 * j]) - points[2 * i];
            const int32_t dy1 = int32_t(points[2 * j + 1]) - points[2 * i + 1];
            const int32_t dx2 = int32_t(points[2 * k]) - points[2 * j];
            const int32_t dy2 = int32_t(points[2 * k + 1]) - points[2 * j + 1];
            const int64_t cross = int64_t(dx1) * dy2 - int64_t(dy1) * dx2;
            if ((cross > -400 && cross < 400) || (i && (cross > 0) != positive))
                return false;
            positive = cross > 0;
        }
        return true;
    }
#endif
    virtual bool hasTouch(void) { return false; }
    virtual bool hasButton(void) { return false; }
    virtual bool hasLight(void) { return false; }
    virtual void task_handler(void) { lv_timer_periodic_handler(); };
    virtual bool isPowersaving() { return false; }
    virtual void printConfig(void) {}
    virtual ~DisplayDriver() {}

    virtual uint8_t getBrightness() { return 255; }
    virtual void setBrightness(uint8_t timeout) {}
    virtual void setActiveBrightness(uint8_t brightness) { setBrightness(brightness); }

    virtual uint16_t getScreenTimeout() { return 0; }
    virtual void setScreenTimeout(uint16_t timeout) {}

    uint16_t getScreenWidth(void) { return screenWidth; }
    uint16_t getScreenHeight(void) { return screenHeight; }

    lv_display_t *getDisplay(void) { return display; }

  protected:
    LVGLGraphics lvgl;
    LVGLDisplay *display;
    LVGLTouch *touch;
    DeviceGUI *view;
    uint16_t screenWidth;
    uint16_t screenHeight;
};
