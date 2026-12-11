#pragma once
#include "PowerFSM.h"
#include "concurrency/OSThread.h"
#include "configuration.h"
#include "main.h"
#include "sleep.h"
#include <memory>

#ifdef HAS_I2S
#include <AudioFileSourcePROGMEM.h>
#include <AudioGeneratorRTTTL.h>
#include <AudioGeneratorWAV.h>
#include <AudioOutputI2S.h>
#ifdef ESP32
#include <driver/i2s.h>
#include <esp_heap_caps.h>

class SafeAudioOutputI2S : public AudioOutputI2S
{
  public:
    SafeAudioOutputI2S() : AudioOutputI2S(1, EXTERNAL_I2S) {}

    bool begin() override
    {
        if (i2sOn)
            return true;
        i2s_config_t cfg = {};
        cfg.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_TX);
        cfg.sample_rate = 44100;
        cfg.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
        cfg.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;
        cfg.communication_format = lsb_justified ? I2S_COMM_FORMAT_STAND_MSB : I2S_COMM_FORMAT_STAND_I2S;
        cfg.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1;
        cfg.dma_buf_count = dma_buf_count;
        cfg.dma_buf_len = 128;
        cfg.use_apll = use_apll == APLL_ENABLE;
        cfg.tx_desc_auto_clear = true;
        cfg.fixed_mclk = use_mclk;
        cfg.mclk_multiple = I2S_MCLK_MULTIPLE_256;
        cfg.bits_per_chan = I2S_BITS_PER_CHAN_DEFAULT;
        esp_err_t err = i2s_driver_install(static_cast<i2s_port_t>(portNo), &cfg, 0, nullptr);
        while (err == ESP_ERR_NO_MEM && cfg.dma_buf_count > 2) {
            cfg.dma_buf_count /= 2;
            LOG_WARN("I2S retry with %d DMA buffers", cfg.dma_buf_count);
            err = i2s_driver_install(static_cast<i2s_port_t>(portNo), &cfg, 0, nullptr);
        }
        if (err != ESP_OK) {
            LOG_WARN("I2S install failed: %d, DMA free=%u largest=%u", err, (unsigned)heap_caps_get_free_size(MALLOC_CAP_DMA),
                     (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_DMA));
            return false;
        }
        i2s_pin_config_t pins = {};
        pins.mck_io_num = mclkPin;
        pins.bck_io_num = bclkPin;
        pins.ws_io_num = wclkPin;
        pins.data_out_num = doutPin;
        pins.data_in_num = I2S_PIN_NO_CHANGE;
        err = i2s_set_pin(static_cast<i2s_port_t>(portNo), &pins);
        if (err == ESP_OK)
            err = i2s_zero_dma_buffer(static_cast<i2s_port_t>(portNo));
        if (err != ESP_OK) {
            LOG_WARN("I2S setup failed: %d", err);
            i2s_driver_uninstall(static_cast<i2s_port_t>(portNo));
            return false;
        }
        err = i2s_set_sample_rates(static_cast<i2s_port_t>(portNo), AdjustI2SRate(hertz));
        if (err != ESP_OK) {
            LOG_WARN("I2S sample rate failed: %d", err);
            i2s_driver_uninstall(static_cast<i2s_port_t>(portNo));
            return false;
        }
        dma_buf_count = cfg.dma_buf_count;
        LOG_INFO("I2S ready with %d DMA buffers", dma_buf_count);
        i2sOn = true;
        return true;
    }
};
#endif
#include <ESP8266SAM.h>

#ifdef USE_XL9555
#include "ExtensionIOXL9555.hpp"
extern ExtensionIOXL9555 io;
#endif

#define AUDIO_THREAD_INTERVAL_MS 100

class AudioThread : public concurrency::OSThread
{
  public:
    AudioThread() : OSThread("Audio") { initOutput(); }

    void beginRttl(const void *data, uint32_t len)
    {
#ifdef T_LORA_PAGER
        io.digitalWrite(EXPANDS_AMP_EN, HIGH);
#endif
        setCPUFast(true);
        rtttlFile = std::unique_ptr<AudioFileSourcePROGMEM>(new AudioFileSourcePROGMEM(data, len));
        i2sRtttl = std::unique_ptr<AudioGeneratorRTTTL>(new AudioGeneratorRTTTL());
        if (!i2sRtttl->begin(rtttlFile.get(), audioOut.get()))
            stop();
    }

    // Also handles actually playing the RTTTL, needs to be called in loop
    bool isPlaying()
    {
        if (i2sRtttl != nullptr) {
            return i2sRtttl->isRunning() && i2sRtttl->loop();
        }
        return false;
    }

    void stop()
    {
        if (i2sRtttl != nullptr) {
            i2sRtttl->stop();
            i2sRtttl = nullptr;
        }

        rtttlFile = nullptr;

        setCPUFast(false);
#ifdef T_LORA_PAGER
        io.digitalWrite(EXPANDS_AMP_EN, LOW);
#endif
    }

    // Set output gain (0.0-1.0+). Default is 0.2; the timer alarm cranks this up
    // for a much louder beep, then restores it. >1.0 clips (harsher, even louder).
    void setGain(float g)
    {
        if (audioOut)
            audioOut->SetGain(g);
    }

    // Fire-and-forget WAV from flash, for the new-message pop (src/pop_wav.h).
    //
    // Deliberately NOT like beginRttl + the caller spinning on isPlaying(): that blocks
    // whoever called it, and the one thread that must never block here is the radio.
    // Stalls of RadioIf waiting on a lock are exactly what has been rebooting this
    // device. So this only STARTS playback; runOnce() below pumps it to the end and
    // tidies up, and nobody waits.
    void beginWav(const void *data, uint32_t len)
    {
        if (i2sWav != nullptr) // a pop already sounding: let it finish rather than stutter
            return;
#ifdef T_LORA_PAGER
        io.digitalWrite(EXPANDS_AMP_EN, HIGH);
#endif
        setCPUFast(true);
        wavFile = std::unique_ptr<AudioFileSourcePROGMEM>(new AudioFileSourcePROGMEM(data, len));
        i2sWav = std::unique_ptr<AudioGeneratorWAV>(new AudioGeneratorWAV());
        if (!i2sWav->begin(wavFile.get(), audioOut.get()))
            endWav();
    }

    bool wavPlaying() const { return i2sWav != nullptr; }
    bool rtttlPlaying() const { return i2sRtttl && i2sRtttl->isRunning(); }

    void readAloud(const char *text)
    {
        if (i2sRtttl != nullptr) {
            i2sRtttl->stop();
            i2sRtttl = nullptr;
        }

#ifdef T_LORA_PAGER
        io.digitalWrite(EXPANDS_AMP_EN, HIGH);
#endif
        auto sam = std::unique_ptr<ESP8266SAM>(new ESP8266SAM);
        sam->Say(audioOut.get(), text);
        setCPUFast(false);
#ifdef T_LORA_PAGER
        io.digitalWrite(EXPANDS_AMP_EN, LOW);
#endif
    }

  protected:
    int32_t runOnce() override
    {
        canSleep = true; // Assume we should not keep the board awake

        // if (i2sRtttl != nullptr && i2sRtttl->isRunning()) {
        //     i2sRtttl->loop();
        // }

        // Pump a pop that beginWav() started. The I2S buffer needs feeding far more
        // often than every 100 ms or the sound breaks up, so while one is playing this
        // thread asks to be run again almost immediately, and only then goes back to
        // idling. canSleep stays false meanwhile so the board does not doze mid-pop.
        if (i2sWav != nullptr) {
            if (i2sWav->isRunning() && i2sWav->loop()) {
                canSleep = false;
                return 2;
            }
            endWav();
        }
        return AUDIO_THREAD_INTERVAL_MS;
    }

  private:
    void initOutput()
    {
#ifdef ESP32
        audioOut = std::unique_ptr<AudioOutputI2S>(new SafeAudioOutputI2S());
#else
        audioOut = std::unique_ptr<AudioOutputI2S>(new AudioOutputI2S(1, AudioOutputI2S::EXTERNAL_I2S));
#endif
        audioOut->SetPinout(DAC_I2S_BCK, DAC_I2S_WS, DAC_I2S_DOUT, DAC_I2S_MCLK);
        audioOut->SetGain(0.2);
    };

    void endWav()
    {
        if (i2sWav != nullptr) {
            i2sWav->stop();
            i2sWav = nullptr;
        }
        wavFile = nullptr;
        setCPUFast(false);
#ifdef T_LORA_PAGER
        io.digitalWrite(EXPANDS_AMP_EN, LOW);
#endif
    }

    std::unique_ptr<AudioGeneratorRTTTL> i2sRtttl = nullptr;
    std::unique_ptr<AudioGeneratorWAV> i2sWav = nullptr;
    std::unique_ptr<AudioFileSourcePROGMEM> wavFile = nullptr;
    std::unique_ptr<AudioOutputI2S> audioOut = nullptr;

    std::unique_ptr<AudioFileSourcePROGMEM> rtttlFile = nullptr;
};

#endif
