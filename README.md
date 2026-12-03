# MeshDeck

MeshDeck is an independent [T-UI](https://github.com/jeeab/t-ui-firmware) fork for using [Meshtastic](https://meshtastic.org/) from a handheld LoRa device. The **LILYGO T-Deck Plus** is the reference hardware. The project aims to bring the same core interface to other devices with a touchscreen, a physical keyboard, or both.

## Screenshots

| Home | Weather | Diagnostics |
| --- | --- | --- |
| <img src="images/meshdeck/home.png" width="240" alt="MeshDeck home with six app tiles and controls for favorites and arrangement"> | <img src="images/meshdeck/weather.png" width="240" alt="MeshDeck weather screen showing current conditions and the start of the forecast"> | <img src="images/meshdeck/diagnostics.png" width="240" alt="MeshDeck diagnostics showing uptime, reset cause and memory figures"> |

Home and Weather show the firmware interface rendered at T-Deck Plus resolution with sample data. Diagnostics was captured on a T-Deck Plus.

## Features

- **Customizable home screen** with pinned conversations, unread counts, and apps you can move between pages.
- **Offline maps** with tiles stored on microSD, a HearHam repeater directory, and a calculator.
- **Weather** with city search, five-day forecasts, and cached results.
- **Settings and diagnostics** with notification tones, volume control, keyboard lock, and memory statistics.
- **English, Italian, and Spanish** for the home screen, favorites, app arrangement, main settings, and weather. Other screens are still being translated.

## T-Deck Plus beta

The public beta uses MeshDeck UI **2026.11.29.1** on the **LILYGO T-Deck Plus with LoRa, ESP32-S3 and 16 MB of flash**. Clean installation in Chrome, automatic touchscreen calibration before the PIN, calibration persistence and bidirectional direct messaging were verified on one device. Day, Night and Auto display modes are included.

**[Install MeshDeck in Chrome or Edge](https://meshdeck.preparacionrealista.es/)** or download the [beta package and release notes on GitHub](https://github.com/Aleph72/MeshDeck/releases/tag/t-deck-plus-2026.11.29.1). A first installation erases internal flash, so back up your configuration, channels and keys before testing. If the device stays in download mode after installation, press Reset with the trackball released. Complete the four touchscreen calibration targets before entering the default PIN **1234**. If calibration times out, use **Alt+C** to retry.

## Roadmap

| Stage | Work |
| --- | --- |
| **T-Deck Plus beta** | Repeat installation and recovery on a second unit, extend stability and battery testing, and complete the beta troubleshooting guide. |
| **Shared input and setup** | Make first boot, calibration, PIN entry, Home and Settings usable with touchscreen or physical controls. Reuse the same screen logic across devices. |
| **First additional models** | Evaluate **RAK WisMesh TAP V2** for touch-only use and **LILYGO T-LoRa Pager** for keyboard and rotary navigation. Validate installation, recovery and messaging on each device. |
| **Further hardware** | Evaluate **Seeed Wio Tracker L2 Pro**, **Elecrow ThinkNode M9** and the original **T-Deck**. Explore **T-Deck Pro** as a separate e-paper adaptation. |

A model is listed as supported after installation, recovery, core controls and messaging have been verified on physical hardware. If you can help test a model or provide a development unit, open a [GitHub issue](https://github.com/Aleph72/MeshDeck/issues) with the exact model and hardware revision.

## Building and contributing

The build uses Python 3.10+ and PlatformIO with the `t-deck-tft` target. See the [technical documentation](README.field.md) for build steps, dependencies, and tests.

Bug reports and contributions are welcome. When reporting an issue, include your device model, MeshDeck version, and steps to reproduce it.

## License and credits

MeshDeck is an independent project based on T-UI and Meshtastic. The [original T-UI README](README.upstream.md) preserves the upstream credits. MeshDeck is distributed under the [GPL-3.0 license](LICENSE).
