# MeshDeck Store — development preview

The first catalog entry is **Stopwatch**, an original offline Lua utility.
This directory contains the source and signed distribution format for the
MeshDeck Store development preview. The current public beta does not include
the Store yet.

## Package format (API 1)

- `catalog.json`: backward-compatible API 1 catalog containing app IDs, display names,
  integer versions, descriptions, required API, permissions, sizes and SHA-256 hashes.
- `packages/<id>.json`: individually signed envelope containing the same
  entry and the base64-encoded Lua source.
- `apps/<id>/`: editable metadata and source.
- `public-key.pem`: store-specific ECDSA P-256 public key. Do **not** trust a
  key downloaded alongside a package at runtime; firmware must pin this key.

Each envelope contains base64 `payload` and DER ECDSA `signature`.
Signatures cover the exact decoded payload bytes prefixed by
`MeshDeck Store v1\n`, using SHA-256. The payload is canonical ASCII JSON.
Catalog and package entry must match exactly. Verify the signed payload before
using any metadata. App IDs are lowercase, strictly restricted to safe
characters. API 1 permits no network, location or radio permissions. Scripts
are limited to 8 KiB; envelopes to 64 KiB. The private signing key must be
kept outside the Git checkout, backed up securely and never published.

## API 2: reviewed native capability

`catalog-v2.json` is the signed catalog for firmware that supports native
capabilities. The API 1 catalog stays unchanged for earlier firmware.
The only API 2 application is **Repeaters**: ID `repeaters`, explicit
`repeater-directory` permission, and an exact signed marker instead of an
executable Lua script. Firmware verifies the installed package before
dispatching to the reviewed native repeater directory. No Lua script receives
network, GPS, radio or filesystem permissions.

Repeaters is not a default Home tile. Install it from Store, open it from Home
or Installed, and explicitly select Update to retrieve the public HearHam
directory over authenticated HTTPS. GPS is used locally to calculate distances;
coordinates are not sent to HearHam. The cached directory is retained on microSD
when the app is removed, so reinstalling does not discard existing offline data.
The native backend is linked in compatible firmware but its screen, queue,
GPS processing and download are activated only while the installed app is open.
This is an optional feature gate, not dynamic native machine-code loading.

## Build and test

```sh
python3 bin/meshdeck-store.py build --key /path/to/private-signing-key.pem
python3 bin/meshdeck-store.py check
python3 qa/field/test-store.py -v
cc -O2 -std=c99 -DMAKE_LIB -Ilib/lua -o /path/to/lua-test \
  lib/lua/onelua.c qa/field/store-lua-runner.c -lm
/path/to/lua-test qa/field/store-stopwatch.lua store/apps/stopwatch/main.lua
```

The Python reference installer verifies the catalog and package, writes one
signed file per app, validates the temporary file, and replaces the previous
file only on success. It refuses version downgrades and changes under an
unchanged version. This reference runs on a computer; it does not guarantee
atomic replacement on embedded FAT filesystems.

## Development firmware

The Store preview provides **Available**, **Installed** and **Updates** tabs.
The first signed catalog is also embedded for an offline trial. Refresh online
fetches from the fixed GitHub repository using authenticated HTTPS and checks
the catalog signature. Downloads and verification do not change Wi-Fi setup
or disable Bluetooth. The download runs outside the UI task. The package
must match the signed catalog entry exactly.

On the microSD card, installs keep their packages in `/meshdeck-store`.
Each ID has two independently verified slots; the highest valid version is
selected. The inactive slot is written and verified on updates, so an
interrupted or damaged write does not replace the last usable package.
Installed apps are discoverable from Home and verified again at launch.
Legacy arbitrary Lua scripts are not accepted as Store apps.

The offline API 1 runtime excludes network, GPS, wall-clock, filesystem and
canvas access; it bounds Lua memory to 128 KiB and each Lua callback by
instruction count and elapsed time. These constraints reduce the impact of
app bugs, but are not a general sandbox for hostile code. Only curated,
reviewed apps should be signed. Native drawing functions remain firmware code.

## Validation and next milestones

Host tests cover signature and hash checks, install, removal, update,
downgrade rejection and recovery from interrupted/corrupt writes. The actual
firmware verifier and Lua runtime are also exercised with host adapters
using ESP-IDF's mbedTLS and cJSON and the repository's Lua sources.

Before a public release, test the firmware on T-Deck Plus: install, open from
Home and the Store, restart with the card, remove, refresh the GitHub catalog,
download, update without reflashing and test an interrupted download.
Check heap/PSRAM and verify that the mesh, existing chats and preferences
are unaffected. No private user configuration belongs in the Store.

The previous public MeshDeck beta remains unchanged.
