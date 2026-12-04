# Research log (redacted)

Chronological working notes from the investigation that led to the fix. Device identifiers, keys, IP addresses and account details are redacted. Files under `private/` and the research-only tools mentioned here (Bluetooth probe, cloud version experiment, APK scanner) are not published. Earlier sections contain hypotheses later disproved; later-dated entries supersede earlier ones. See the [README](../README.md) for the summary.

# ETaker F1000 Pro: independent settings access

Research date: 2026-11-03. Scope: F1000 **Pro**, not the original F1000 or F2000.

## Main finding

The F1000 Pro manual explicitly specifies **Smart Life**, the Tuya app, for pairing and configuration. This makes Tuya data-point discovery and possibly local-network control the best initial investigation path. There is no need to begin by opening the charger or replacing its firmware.

**Concrete community lead:** [Tuya Local PR #4655](https://github.com/make-all/tuya-local/pull/4655) contains a 35-parameter F2000 schema and proposed Home Assistant profile. Its author explicitly suggests F1000 Pro compatibility but had no Pro to test. The PR is closed, not merged. See F2000-reference-dps.md for a compact reference and limitations. This materially strengthens the Tuya route, but is not a verified Pro integration.

**Current verified access:** authenticated direct BLE status reads and the actual Pro cloud model are available; see the dated findings below and F1000-Pro-model.json. LAN protocol access and controls beyond the app remain unverified. The probes have not changed charger settings.

The owner's experience is that ETaker no longer responds by email, phone, or its official form, and the product is deeply discounted. Treat manufacturer assistance as unavailable for this project. A surviving storefront is not evidence of usable support.

## Preserved manual

F1000-Pro-manual.pdf is a downloaded 27-page Pro manual from Wayfarer Vans [S1]. Page references below are PDF page numbers, counted from the cover. Text was read directly using macOS PDFKit, rather than relying on search-engine summaries or a manual site's generated overview.

Cover: version V0, January 3, 2025. SHA-256: `09fac9cc5504ac6b0706edd21fa2346b4b1f41e41dfeb28194627bc7fc6530d1`.

## Documented controls

| Area | Documented capabilities | PDF pages |
| --- | --- | --- |
| Main screen | Main run switch; separate alternator, solar, ETaker and DC port switches | 19 |
| Monitoring | Port power/voltage, device temperature, fan speed | 19, 24 |
| Alternator input | Alternator charging mode, configurable input power and voltage; FAQ explicitly mentions adjusting starting voltage | 19, 25 |
| Alternator reverse mode | Charge Car Bat and Activate Car Bat modes | 20 |
| Solar port | Solar input, or DC output at 12/24/36/48 V | 21 |
| DC port | Constant-voltage output, battery charging, or power-station charging | 22-23 |
| Battery charging | Independent charging voltage/current and pre-charging voltage/current | 23 |
| Power-station charging | 24 V or 48 V solar-panel-output simulation | 23 |
| Persistence | Previous port parameters retained after power loss | 24 |

Important distinctions:

- The manual says parameters cannot be modified during operation (p.24). A disabled setting may be an operating-state interlock, not a hidden-setting restriction.
- At least two ports must be configured for normal operation (p.24).
- ETaker and DC outputs do not charge simultaneously when both are enabled: ETaker has priority, then DC (p.24).
- The manual describes pre-charge as reduced-current charging below a voltage threshold (p.23). It does not establish a configurable complete multi-stage battery charging profile.
- Temperature and fan speed are documented as telemetry. A configurable fan curve or thermal cutoff has **not** been established.
- Solar charging priority is advertised in the manual (p.4), but an adjustable priority parameter has not been identified.
- Long-press power-off turns off the wireless module; Wi-Fi cannot wake it in this state (p.24).
- Do not infer exact adjustment increments or electrical limits from the F2000. Those require the Pro's actual app/schema and hardware label.

## Active issue: overnight charging does not resume

Owner report (2026-11-03): after sitting overnight, the F1000 Pro's lights pulse and neither solar nor alternator charging resumes until an app action or power-button restart. The owner has seen other reports of this behavior. The goal is unattended charging resumption, particularly at sunrise, not higher electrical limits.

### Current on-site observation

On 2026-11-03 the owner brought the laptop to the converted van and confirmed the charger is **pulsing and not charging despite available input**, with Smart Life accessible and its **main run switch showing ON**. Freshness of telemetry, the specific pulsing LED, port states, errors, receiving battery/power-station model and exact successful recovery command have not yet been captured. Do not treat the displayed ON value alone as verified internal controller state.

The owner uses Smart Life over Bluetooth on a GrapheneOS phone and has KDE Connect available. The van generally has no Wi-Fi access except when parked near a network; the desired solution must work without Internet access. An advertised charger Wi-Fi network is suspected, not confirmed. Preserve the existing pairing. KDE Connect may transfer screenshots but is not a Bluetooth protocol bridge.

The laptop has a Wi-Fi interface and Swift; `adb`, `blueutil` and `kdeconnect-cli` were not found on its command search path. Initial observation involved no laptop connection; subsequent direct BLE discovery is recorded below.

The supplied Smart Life screen is named `EtakerF1000Pro_V2` (not proof of firmware version). Run, alternator, solar and DC switches show ON; ETaker output is OFF. Solar reads 34.0 V / 0 W; DC reads 0.0 V / 0 W with a separate 36V label whose meaning is not yet verified. Alternator reads 12.4 V, below the configured 13.0 V starting threshold, with a 500 W limit. Temperature is 17 C and fan speed 0%. The owner confirms solar voltage changes over time, STA and ERR are both unlit, and another light pulses. The exact pulsing indicator remains unconfirmed: do NOT identify this as breathing STA. The output is connected to a **Bluetti Elite 200 V2**. The owner has already tried many settings and requests direct device access, not more configuration experiments.

### Smart Life device identity

The owner's Device Information screenshot (2026-11-03, phone time 14:18) shows:

- Virtual ID: `<old-device-id>`.
- MAC field: `<mac-address>`. The screenshot does not identify whether this is a Wi-Fi or Bluetooth MAC; it cannot yet be equated to the observed BLE peripheral.
- IP field: `67.161.78.*`, a masked public-address value, not a usable local charger endpoint. This screen alone does not establish the charger's current network connectivity.
- Time zone: `America/Los_Angeles`. This does not determine the Tuya account's cloud data center.

No local key, internal Tuya UUID, product ID or firmware version is shown. The Virtual ID is distinct from the Mac's CoreBluetooth peripheral UUID below. Owner accepts sharing ordinary device identifiers; keep authentication material in local files when obtained.

### Direct Bluetooth probe results

### Firmware inventory: Main Module and MCU Module

The owner wants recovery implemented inside the charger rather than an external Bluetooth watchdog, and asked whether its firmware can be retrieved. The supplied successful **Get Update Information** response (timestamp `1793751511730`, 2026-11-03 16:18:31.730 PST) identifies two components:

| Tuya module label | Channel / type | Current version | Firmware key | Last upgrade time |
| --- | --- | --- | --- | --- |
| Main Module | 0 / 0 | 3.1.28 | `key83r5jq9qqeaxt` | 0; no usable timestamp |
| MCU Module | 9 / 9 | 1.5.3 | `keyuhjg5gpc7tydk` | 1781215862 |

Both entries have `control_type: 0`, `dev_type: 0`, `timeout: 0` and `upgrade_status: 0`. The numeric status semantics have not been verified. Interpreting the MCU upgrade timestamp as Unix seconds gives **2026-06-11 22:11:02 UTC / 15:11:02 PDT**; this is cloud-reported metadata, not independent proof of an installation or a newly available update.

MCU version **1.5.3** matches actual BLE DP 132, making that component the leading candidate for charging-control investigation, not proof of which chip/function owns the fault. The Main Module firmware key occurs at **byte offset 96** in the captured 121-byte BLE device-info payload. The MCU key does not occur there. This identifies that particular extension string but not the surrounding field layout, chip architecture or memory map.

The response contains **no package URL, offered version, image size or checksum**. A firmware key is an identifier, not an established download URL or flash-read credential. No firmware image has been obtained, no direct BLE flash-read operation is known, and no update has been initiated. Next investigate an existing read-only mobile OTA metadata lookup or a published package; do not invent firmware URLs, confirm an update to obtain a file, or substitute Main Module firmware for the MCU image. External automatic recovery remains unimplemented and is not the user's preferred solution.

#### Direct MCU firmware lookup: accepted, no image offered

Inspected the existing [Cloudcutter upgrade lookup](https://github.com/tuya-cloudcutter/tuya-cloudcutter/blob/main/profile-building/check_upgrade.py) and its [API transport](https://github.com/tuya-cloudcutter/tuya-cloudcutter/blob/main/profile-building/tuya_api_connection.py). The actual lookup is `tuya.device.upgrade.get`, API version `4.3`, with `type: 9` for MCU firmware. It signs sorted query fields with MD5 and encrypts the JSON body with AES-128-ECB/PKCS padding using the device `sec_key`. The old script's app token is used to select a region, not included in this upgrade request. Its pairing/token acquisition workflow was not run; no Cloudcutter exploit, device activation, firmware update or re-pairing was performed.

Added tools/get_firmware_metadata.mjs as a narrowly scoped implementation: pinned device/product/UUID, fixed type 9 and lookup action, **HTTPS only** to `a.tuyaus.com/d.json`, 20-second timeout, 1 MiB response limit, no redirects/retries/HTTP fallback, and mode-0600 exclusive output creation. The upstream code uses HTTP; HTTPS was tested successfully here. Offline self-tests passed for signing, encryption round-trip, fixed MCU query, API errors and invalid inputs. No new packages were installed.

**Live result, 2026-11-03 16:21:24 PST:** one authenticated metadata request completed and its encrypted response decoded to `{"t":1793751684,"success":true}`. There is **no `result`, URL, version or checksum** in that response. Saved privately in private/mcu-firmware-lookup.json. This establishes a working metadata lookup but no offered firmware package for that request. It does not establish that older/current images are unavailable everywhere, that the firmware key is invalid, or that direct flash extraction is possible. No image was downloaded and no update-start or charger control command was sent. Further firmware retrieval requires another actual package source or identifying the hardware and assessing readout access; repeated identical lookups are not a new extraction method.

### Request-only version override investigation

The owner prefers **not to open the charger** and approved investigating whether Smart Life's update lookup can present a lower current version without changing the charger or its cloud record. This is not authorization to start an update, re-pair the device, modify version reports or enable an external recovery watchdog. The existing device-side firmware lookup supplies device ID, type and timestamp, but no installed-version parameter.

Searched the full Android report inside the 16:04:19 ZIP for `tuya.*` / `thing.*` OTA, upgrade and firmware API identifiers: no matches. The actual internal main-report filename ends **16-04-20.txt**, one second later than the archive name. The ZIP contains no APK. These absences do not identify the app's lookup request or prove a version override is impossible.

Tuya's published [Android React Native OTA wrapper](https://github.com/tuya/tuya-home-sdk-react-native/blob/master/sdk/android/src/main/java/com/tuya/smart/rnsdk/device/TuyaOTAModule.java) calls `TuyaHomeSdk.newOTAInstance(devId).getOtaInfo(callback)` and accepts only the device ID for that lookup. `startOta()` is a separate method and was not invoked. This public wrapper does not expose a current-version argument, but the underlying SDK may construct additional fields; it is not the implementation of this phone's current Smart Life app. No request-only version override has been verified and no guessed fields have been sent.

Initial preparation installed official Android platform tools **37.0.1** via Homebrew; the first ADB check listed no attached devices. The owner subsequently connected and authorized the Pixel 9. No root, bootloader unlock or app replacement was needed.

#### Installed Smart Life 7.12.6: exact request found

ADB reports `com.tuya.smartlife` version **7.12.6**, version code **878**. Copied its installed base APK to private/smartlife-base.apk, **157,349,852 bytes**, mode 0600, SHA-256 `fd7596e77ba1744fe83bb3bdac7aa9379418ae71ac2a0127a647e83a016c706c`. The installed arm64 and display-density split APKs were listed but not copied because the relevant Java code is in the base. No phone account data or app-private storage was extracted.

Installed **JADX 1.5.6** and its Homebrew dependencies (including OpenJDK 27; Homebrew also upgraded shared dependencies). Added tools/DexReferences.java, a read-only scanner using JADX's bundled DEX parser. Its first compile/run located three instruction references to `thing.m.device.upgrade.info`, avoiding whole-app decompilation. Decompiled only the following relevant classes into private storage:

- ii60.java: `getBLEOTAUpgradeInfo` calls **`thing.m.device.upgrade.info`, API `1.2`**, through `a20.a(..., "devId", deviceId, true)`.
- dpdbddb.java: general-device metadata method uses the same action/version and `devId` through `vw9.a`. Update confirmation, cancellation and auto-update-setting methods are separate; none were invoked. Alternative `s.m.upgrade.info` methods are present but their full caller/parameter semantics have not been established.
- vw9.java creates `ApiParams(action, apiVersion)` and inserts the named POST field. a20.java does the same plus the session-required flag. Neither helper adds an installed-firmware version.

Thus **no request-only firmware-version override is present in these verified builders/helpers**. The API version `1.2` is not MCU firmware version `1.5.3` and must not be changed as a firmware-spoofing shortcut. This is static evidence for the inspected paths, not a runtime trace of every network interceptor or proof that no other route exists.

Extended tools/get_mobile_credentials.py with **`--firmware-info`**. After one password login and the existing exact-device identity/key validation, it calls the installed client's `_mobile_call("thing.m.device.upgrade.info", "1.2", {"devId": DEVICE_ID})` once. Results go to the separate mode-0600 **private/mobile-firmware-info.json** output; existing output is refused before prompting, and both original credential files are preserved. No API/firmware version spoof, update confirmation, pairing or charger command is implemented. The private library method's signature and delegation to `_call` were verified in installed tuya-mobile 1.2.0 source.

All **seven existing/extended credential tests passed**, including exact API fields, identity mismatch abort, private output, no overwrite, preservation of the original key files, single login and authentication-error secrecy. Java/Python editor diagnostics were clean.

**Live app-matched lookup completed, 2026-11-03 16:36:38 PST:** the owner entered the password directly in the hidden terminal prompt. Login, exact-device identity validation and the single metadata request succeeded. private/mobile-firmware-info.json contains `success: true`, `status: "ok"`, with the same Main Module **3.1.28** / MCU Module **1.5.3**, types 0/9 and firmware keys reported by the developer API. Neither module has a package URL, offered `version`, image size or checksum. Both additionally report **`disableBleDirectOTA: false`**; this flag does not establish that a package exists, that a downgrade is allowed, or that firmware can be read back. Response/device/module identity, absence of offered URL/version and mode 0600 were verified with Node assertions. Original credentials were preserved; no password/session token was saved.

The exact mobile request is now independently exercised, not merely inferred from a public SDK wrapper. We still have **no verified request-only lower-version override and no firmware image**. Static builders accepting only `devId`, plus these results, are consistent with server-side version comparison but do not prove all server behavior. Investigating or changing a separate version-reporting path would be a new step; no cloud version record, charger firmware or auto-update setting has been changed. The charger enclosure and installed Smart Life application remain untouched. ADB remains available on the authorized phone; only package paths/version and the base APK were read.

#### Version-reporting path traced: separate cloud mutation

Following the owner's approval for **read-only tracing**, located the actual version-reporting methods in the copied Smart Life 7.12.6 APK using tools/DexReferences.java. No phone or cloud call was made for this tracing step. The relevant single-module path is:

- pdbbqdp.java builds **`thing.m.device.version.update`, API `4.2`**, with POST fields **`devId`, integer `channel`, string `version`**, and requires a session. v2a.java confirms the helper simply inserts the channel and version fields. This is separate from the read-only `thing.m.device.upgrade.info` lookup and is intended to update cloud metadata; it has not been called by our tools.
- The same class builds **`thing.m.device.versions.update`, API `1.0`**, with `devId` and `versions` containing a JSON-serialized array of channel/version objects. Some channel-1/Thread cases add metadata or a channel-6 entry; do not substitute this broader operation for a targeted MCU report.
- bqddqpq.java invokes the single-module report after an OTA-success callback. Its channel mapping converts internal OTA type **1 to cloud channel 9** (MCU), and type **0 to cloud channel 1**, NOT the developer inventory's Main Module type 0. This distinction rules out blindly reusing Main Module inventory types as BLE version-report channels.
- pbpdbqp.java copies `deviceVersion`, `mcuVersion` and `otaChannelList` from the parsed BLE `DeviceInfoRsp` into the controller. Its module-list handler also accepts a nonempty version list and uploads it when a device ID is present.
- The successful-connection handler can upload the module list through `dbpdpbp()` when device type is 100, 102, 200, 300 or 400, excluding a `connectType == 2` early-return path. This is evidence that ordinary app activity can refresh cloud versions, not proof that this particular charger's current connection takes that branch. Do not promise a spoof would persist.

The installed app therefore provides a **concrete cloud version-reporting mechanism** that could be a candidate for a lower-version experiment. It is **not a request-only override**: changing the comparison value would mean intentionally reporting a false installed version to a state-changing endpoint. Static code does not establish that the server accepts lower versions, that doing so releases an image, that restoration is accepted, or whether an eligible update could interact with automatic-update settings. No false report, reset, update confirmation, OTA setting change or new API lookup was sent. The actual MCU remains reported as **1.5.3**; a controlled cloud-metadata experiment requires separate authorization and a restoration/verification plan. The enclosure stays closed.

#### Authorized guarded cloud-version experiment

The owner explicitly approved a lower-MCU-version cloud-record test after checking automatic-update settings and preparing restoration. They are **no longer in the van**, but can return if physical access becomes necessary. The authorized experiment is cloud-only; no enclosure opening, BLE commands, actual firmware installation or automatic-update-setting changes are included.

Verified automatic-update semantics from the installed APK: zgs.java passes `value == 1` to BaseOtaUpdateActivity.f4, which directly sets the checkbox. OtaAutoUpgradeRespBean.java contains the integer `value`. The guard requires an explicitly returned integer **0** from `thing.m.device.upgrade.auto.switch.get` API `1.0`; null/missing/Boolean/string/other integer values or API failure abort before any version write. It does not copy the SDK callback's fallback of treating a missing bean as zero.

Added tools/cloud_firmware_probe.py, reusing the existing identity validation and one-attempt hidden-password login. It pins the two known module identities, unchanged Main Module 3.1.28, MCU 1.5.3, and the previously observed upgrade-status values. It first reports the **existing MCU version 1.5.3** and verifies readback as a restoration-path check. Only after that does it attempt **1.5.2 once**, query the app's firmware-info endpoint, and restore **1.5.3** in a `finally` block even if the lower-version request times out or its result is ambiguous. `1.5.2` is a test comparison value, not a verified historical release or a firmware image selected for installation.

Restoration has at most two attempts, requires explicit API acceptance and a subsequent original-version readback, and emits **RESTORATION_UNVERIFIED** if not established. `--restore-only` supports a new login and restoration without another spoof. Each step is flushed/fsynced to a new exclusive mode-0600 timestamped JSONL audit under private storage before/after requests. No password/session tokens are recorded. The script contains no update-confirmation, auto-switch-save, pairing, reset, or BLE operation. Cloud caching, concurrent device/app reports, server rejection and network failure can still prevent the intended result; do not call restoration successful without the audited readback.

All five focused tests passed, covering exact write sequence/scope, fail-closed auto-update values, restoration after an uncertain write/lookup failure/cancellation, bounded restoration failure, identity guards and audit permissions/no overwrite. Editor diagnostics were clean.

**Live guard result, 2026-11-03 16:51:50 PST:** after successful login and exact-device identity validation, Tuya returned `success: true`, `result.value: 1` from the auto-update-setting query. **Automatic firmware updates are enabled.** The script correctly stopped with `ProbeBlocked` before the inventory check or any version write. Audit: private/cloud-version-20261104T005145840841Z.jsonl, mode 0600. Node assertions verified that its only experiment API request was the read-only auto-switch query; no version update, lower-version attempt, auto-switch save, or OTA confirmation ran. No restoration is needed for this attempt.

The owner subsequently explicitly approved **disabling automatic firmware updates, verifying off, retrying the guarded version test, and leaving automatic updates disabled afterward**. This supersedes the earlier no-auto-setting-write constraint for this one operation; no firmware installation or device-control operation is authorized. The owner remains away from the van.

The opt-in `--disable-auto-updates` uses the APK-verified `thing.m.device.upgrade.auto.switch.save` API `1.0`, fixed device ID and integer `value: 0`. It only saves after a successful explicit enabled-value read, requires explicit save acceptance and a fresh integer-zero readback before any version report, and never enables updates. Unknown setting responses still block. Existing disabled settings require no save. A save timeout or failed readback stops before all version reports.

Before this live retry, all **11** focused tests pass and restoration has been hardened so audit I/O failure cannot prevent a best-effort original-version report and verification. Only original-version restoration/readback may continue after logging failure; the lower-version attempt may not. A simulated full disk after the lower report verifies this behavior. Process termination, repeated interruption, network/server failure or independent device/app activity still cannot be made rollback-proof. This checkpoint precedes the authorized live retry; its result must be recorded separately.

#### Firmware package retrieved; original cloud version restored

**Live success, 2026-11-03 16:56:05-16:56:06 PST:** private/cloud-version-20261104T005508231884Z.jsonl records the complete authorized sequence:

- Exact-device login/identity validation succeeded. Automatic-update setting changed from integer **1 to 0**, save returned true, and a fresh readback returned integer **0**. Automatic updates were deliberately **left disabled**. The subsequent firmware offer also reported `autoSwitch: false`.
- Same-version MCU channel-9 report of **1.5.3** returned true and read back correctly.
- The single lower-version report **1.5.2** returned true. The following inventory reflected **1.5.2** and offered an MCU **1.5.3** package with `canUpgrade: true`, `diffOta: false`, firmware key `keyuhjg5gpc7tydk`, and description `Fixed known bugs to improve stability`.
- Restoration of MCU **1.5.3** returned true. The final inventory again reported Main Module **3.1.28** and MCU **1.5.3**, with the original firmware keys, last-upgrade times and `upgradeStatus: 0` values. This is verified cloud-record restoration, not a device firmware change.
- No OTA confirmation/start, BLE write, physical charger control, pairing or enclosure access occurred. The owner's absence from the van did not prevent this cloud-only experiment.

After that restoration was verified, the exact returned HTTPS URL was downloaded locally with redirects forbidden, a 30-second timeout, a strict 109,360-byte limit and exclusive mode-0600 output. The actual size and published MD5 matched before saving:

- Artifact: private/F1000-Pro-MCU-1.5.3.bin
- Size: **109,360 bytes**
- MD5: `cd05affc42decd0359188047f76a8388` (matches the API offer)
- SHA-256: `678ee3c57a9a4f7ffe3fe29d1170f06aad4cb4a7876f58609b2984a5f90b6201`
- Source: `https://usimagesd1448c85ulz2o4.cdn5th.com/smart/firmware/upgrade/bay1701420970627bgbF/1777547122089335ebcc8.bin`

The package is the **same version already reported installed**, not a newer fix. Its published MD5 verifies download consistency, not a cryptographic firmware signature or suitability for modified-image installation. A bounded static scan finds a plausible Cortex-M vector table at file offset **192**, beginning with stack value `0x20008140`, reset vector `0x080081b5`, then exception vectors in the `0x08008xxx` region. This supports further offline inspection but does not identify the exact MCU or establish a supported readback/flashing method. No firmware was installed, and the overnight-recovery fault remains unresolved.

The preceding attempt private/cloud-version-20261104T005439235278Z.jsonl stopped with `TuyaMobileInvalidAuth` before identity verification or any experiment request; it made no setting/version changes.

The owner provided local credentials in .env, variable names `TUYA_USER` and `TUYA_PASSWORD`. Values were not displayed or copied into these notes. Its permissions were restricted to **0600** and .gitignore already excludes `.env` and `.env.*`; there is currently no Git worktree. Future login work may use this owner-provided local credential file without printing values or putting them in command arguments. The successful experiment above used the hidden prompt; the current probe does not yet automatically load `.env`.

#### Offline MCU analysis: command handling, latches and PV retry

Analysis performed locally against the original downloaded image, SHA-256 `678ee3c57a9a4f7ffe3fe29d1170f06aad4cb4a7876f58609b2984a5f90b6201`. **No charger/cloud connection, setting change, firmware patch or installation occurred during this analysis.** The previously disabled automatic updates remain intentionally unchanged.

Added [tools/inspect_mcu_firmware.py](../tools/inspect_mcu_firmware.py) and [tools/test_mcu_firmware.py](../tools/test_mcu_firmware.py). Installed `capstone==5.0.7` and `unicorn==2.1.4` in the existing project virtual environment. The inspector refuses a different image hash and performs only local reads. It recognizes Thumb instructions, PC-relative literals and adjacent `movw`/`movt` address pairs; linear reference scans are heuristic and can decode data as instructions. The tests execute bounded blocks of the actual original machine code with read/execute-only active application flash and synthetic RAM. The reporting tests stub the outbound DP-report function. The later receiver tests additionally model staging-flash writes, hardware CRC results and metadata commits, as detailed below. This is **not** full-firmware or real-hardware emulation.

**Image layout verified:** 192-byte container header, 109,168-byte application body, load base `0x08008000`, initial stack `0x20008140`, reset entry `0x080081b4` (Thumb vector has bit zero set). Reset instructions decode successfully; floating-point instructions elsewhere support a Cortex-M with FPU, but the exact MCU model remains unidentified. Later analysis below identifies the header/body checksums as CRC-32/MPEG-2, rather than ordinary reflected CRC32. Packaging consistency alone does not establish safe installation.

**No hidden writable DP was found in the normal dispatcher.** At `0x08013578`, the firmware subtracts 101 from the incoming byte ID, rejects offsets greater than 34, and dispatches using the byte table at `0x080135a0`. All 35 entries match F1000-Pro-model.json: precisely 21 writable callbacks and 14 read-only/default entries. IDs outside 101..135 also take the default path. This does not rule out factory commands or other protocol paths, but there is no additional advanced-setting DP in this dispatcher.

Relevant callbacks:

| DP | Meaning | Callback |
| --- | --- | --- |
| 107 | PV switch | `0x08013844` |
| 108 | PV mode | `0x080138a0` |
| 116 | DC switch | `0x0801343c` |
| 117 | DC mode | `0x08013498` |
| 127 | RUN | `0x08013924` |
| 134 | Alternator detection | `0x08012f24` |
| 135 | Alternator start voltage | `0x08012fac` |

**RUN has a verified fault-reset side effect, not merely an output-enable value.** The chain established by disassembly and bounded execution is:

1. DP 127's callback sets bit 3 (`0x08`) at RAM `0x20003148`, stores the decoded requested value at `0x200031c0`, and reports DP 127. The tested callback body does this for both OFF and ON; it does not compare the old value in this block.
2. At `0x0801fcca`, if the DC/system latched word `0x2000455c` is nonzero **and** that command flag is set, the control bridge sets bit 5 (`0x20`) at `0x20004598`. It consumes the command flag whether or not a fault is present.
3. At `0x08014330`, the live control routine consumes bit 5, zeroes the entire word at `0x2000455c`, and clears that request bit while preserving unrelated flags.
4. Nearby code ORs detected conditions into this latched word. This supports a concrete explanation for why a RUN action can restore output after certain faults. It does **not** establish that this latch caused the observed overnight failure; its live contents were never captured.

The normal fault-report path maps bits of this DC/system word to `301` (bit 0), `302` (bit 2), `801` (bit 4), and `802` (bit 5). The historical solar code `202` comes from a **different** word, so it must not be conflated with this RUN-reset latch.

**PV code 202 and internal retry:** the branch at `0x08019726` tests bit 1 of the PV fault word at `0x200046a0` and reports literal `202` from flash `0x0802297e`. A separate routine at `0x0801f600` increments a 16-bit counter at `0x200069ec` while PV state `0x20004698` equals **3**, resets the counter when the state differs, and clears the PV fault word once the updated counter is at least **5001**. Its caller at `0x08019986` is gated by a change in software tick `0x200030a0`. The tick period and the exact meaning/entry conditions of state 3 remain unresolved; **5001 calls is not yet a verified number of seconds**. Tests cover the 5000/5001 boundary and the different-state guard. There is already a state-dependent internal recovery path; adding blanket retry logic before understanding it could be unsafe or redundant.

**Why the cached fault can remain stale:** in the normal reporting branch `0x08019618..0x080198a0`, the firmware prioritizes ALT, then PV, then DC/system faults and reports a selected three-character code on DP 133. With all three words zero, it returns success **without calling the report function**, rather than emitting a clear/zero value. Emulation verifies all-clear produces no report, PV bit 1 produces `202`, DC bit 2 produces `302`, and an ALT fault takes priority over concurrent PV/DC faults. This is a concrete mechanism compatible with the old cloud `202` persisting after recovery; it does not prove there is no other clearing path elsewhere or establish the current physical fault.

Verification:

```sh
.venv/bin/python tools/inspect_mcu_firmware.py --self-test
.venv/bin/python tools/inspect_mcu_firmware.py --dp-table
.venv/bin/python tools/inspect_mcu_firmware.py --start 0x08013924 --length 0x6c
.venv/bin/python tools/inspect_mcu_firmware.py --start 0x0801fcca --length 0x5e
.venv/bin/python tools/inspect_mcu_firmware.py --start 0x08014330 --length 0x2c
.venv/bin/python tools/inspect_mcu_firmware.py --start 0x0801f600 --length 0x86
.venv/bin/python -m unittest discover -s tools -p test_mcu_firmware.py -v
```

The inspector self-test and all **six** firmware test methods pass, including their multiple state combinations; editor diagnostics are clean. The original image remains hash-pinned and unmodified. No thresholds, current protections, fault latches or retry routines were patched. The next useful investigation is offline tracing of PV state-3 entry/retry scheduling and RUN's other state-machine effects; neither a safe permanent fix nor the overnight root cause is established yet.

**Controlling test constraint, owner clarification 2026-11-03:** every reproduction of the failure requires waiting a **full day**. Treat each device failure-state test as a scarce opportunity, not a cheap iterative check. The stuck-state/RUN-recovery capture already exists, and the owner does not expect a fresh fault report during this daily failure. Do not repeat an ordinary capture without identifying a new observable that can distinguish specific hypotheses. Prioritize offline analysis and emulation; prepare any justified device test in advance to collect the necessary evidence together within one daily opportunity. Do not consume a failure state with RUN/reset before its planned observations are complete.

#### Continued PV analysis and custom firmware feasibility

The owner authorized continuing offline analysis and **considering how to push custom firmware**. This is not authorization to start OTA, upload a candidate, replace boot metadata, flash, or open the enclosure. All work below stayed local; no cloud login, BLE connection or device mutation occurred. Temporary modified image variants existed only in test-process memory and were never saved as flashable artifacts.

**PV recovery timing and gates, verified with original-instruction emulation:**

- At `0x08015ae0`, any nonzero PV fault word forces state **3**. The state dispatcher at `0x08015cfa` calls `0x0801c368` for state 3; its tested exit at `0x0801c37a` returns to state **0** only once the PV fault word is zero.
- SysTick's vector points to `0x08008c88`, which increments the retry scheduler tick. Initialization at `0x0801ec80` divides the stored core-clock value at `0x20000010` by **1000** and passes it to SysTick setup. Setup uses processor-clock SysTick and reload-minus-one. This establishes an intended **1 ms** tick, conditional on the recorded core clock being correct.
- The retry routine executes once when the main loop notices a changed tick; it does not replay every missed tick. Consequently, 5001 consecutive state-3 calls represent **roughly five seconds at nominal servicing**, not a guaranteed wall-clock deadline. Main-loop delays extend it. The earlier claim that the tick period was wholly unresolved is superseded by this initialization trace.
- State 0's startup gate at `0x0801c3e8` requires the low two bits at `0x20004578` to equal **1**, the halfword at `0x200046a2` to equal **2**, and either the PV input float at `0x20004680` to exceed **15.5** or the mode halfword at `0x200046a4` to equal **1**. Tests verify that equality at 15.5 does not satisfy the voltage branch, 15.6 does, and high voltage cannot override the other two gates.
- These results narrow investigation toward startup permissions/state transitions as well as faults. They do **not** establish which gate is wrong during the daily failure. Symbolic meanings of the shared selector and PV gate still need tracing. The existing 34.7 V stuck-state observation alone cannot show whether those internal permissions were satisfied.

**Container checksums now resolved:** CRC-32/MPEG-2, polynomial `0x04c11db7`, initial value `0xffffffff`, non-reflected input/output, no final XOR. The standard `123456789` check is `0x0376e6e7`. On the actual package:

| Offset | Observed meaning |
| --- | --- |
| `0x00` | CRC over header bytes `0x04..0xbf`: `0x65719933`. Earlier identification as a fixed magic value was incorrect. |
| `0x08`, `0x0c`, `0x10` | Application address `0x08008000`, body length 109168, body CRC `0xf5513b5c`. |
| `0x30`, `0x34`, `0x38` | Staging descriptor: address `0x08024000`, same body length and CRC. |
| `0x14`, `0x3c` | Raw values `0x153`, `0x154`; their precise bootloader interpretation remains unverified. Do not advertise the latter as an available newer release. |

The MCU CRC wrapper at `0x080118f4` requires a multiple-of-four length and byte-swaps input words before the hardware CRC call, consistent with the tested byte-order result. All original file bytes remain unchanged.

**Application-side update receiver, verified in bounded emulation:**

- Callback `0x0801a4a8` forwards data pointer, offset and length to `0x0801d2a0`, setting its initial flag when offset is zero. Its zero-length path calls `0x08010f8c`. Subsequent recovery investigation traced that routine: it checks the staged-body CRC and boot-metadata CRC, then calls ordinary system-reset routine `0x08009068` only if both match. No boot-success or rollback check was established in this path.
- Receiver separates the 192-byte header into RAM `0x20004868`, buffers body data in 8192-byte blocks at `0x2000492a`, and initializes its flash destination to `0x08024000`.
- It calls writer `0x0802164c` for full blocks and the final partial block. On completion it checks the staged address/length/CRC using the descriptor at header offsets `0x30..0x38`.
- If CRC matches, it copies existing boot metadata, replaces a descriptor with the incoming values, recomputes the metadata-header CRC, and calls writer `0x08008fcc`. Disassembly of that writer targets metadata flash `0x08004000`; the emulation intercepts this call and does **not** model erase/program failures or boot behavior.
- Tests feed the complete stock package in 1024-byte chunks. They also test a flipped body byte with stale checksums and a flipped byte with recomputed body/header checksums, all in memory. Stock and recomputed variants produce exactly one metadata-commit call; stale-checksum data is staged but produces no metadata commit. Staged bytes and total lengths match each supplied body, with writes confined to the modeled staging region.
- The test models hardware flash writes and returns independently calculated CRC values at hardware boundaries. It shows that **this application receiver's completion gate is checksum-based**, not that the complete device accepts unsigned custom firmware. Bootloader verification, version policy, copy/activation logic, power-loss recovery and rollback are not established. The downloaded image excludes the lower flash region containing the bootloader/metadata.

**Stock Android OTA path:** selectively decompiled installed APK classes remain private. qqpppqd.java reads a local binary and passes its bytes, product ID, type and version into the protocol layer; internal MCU type **1** maps to cloud channel **9**. The newer bqddbpd.java flow matches the known JSON channel numbers and secret-key methods. Its exact runtime factory selection was not found in the saved credential metadata, so compatibility is strongly supported but not proven by an OTA capture.

The inspected flow uses authenticated session commands **12..16**: request, file information, resume offset, data chunks, and finish/result. qpqpppd.java constructs metadata containing type, an 8-byte product-ID field, four version bytes, whole-file MD5, size and CRC32; chunk packets contain type, index, size, a chunk checksum and data. Endianness/checksum helper implementations and response parsers still need validation before implementing a sender. No updater was added to the working read-only Swift BLE tool.

**Signature blocker:** the inspected OTA-start response handler requires permission and OTA protocol version 3. If `flag2 == 1`, it obtains a firmware signature through `ActionOtaResponse.querySignInfo(signatureAlgorithm, keyVersion, ...)` and sends the signature before file information. The callback uses the device's cloud channel. We have **not** sent OTA-start and do **not** know this charger's response flag. The downloaded cloud offer's `sign` field is not evidence that arbitrary modified data will pass this step. Do not assume a recomputed CRC or MD5 bypasses a required signature.

**Practical route and remaining gates:** a standalone local BLE uploader, reusing the already verified authenticated connection, is the most plausible closed-enclosure transport. It would send a separately validated MCU container and honor the stock request/metadata/resume/chunk/result sequence. An app file substitution or cloud version spoof is not needed as the proposed transfer mechanism; the earlier spoof was only used to retrieve stock firmware. However, an actual trial must wait for a decision on the signature requirement and a credible recovery plan. Even an OTA-start request must not be labeled read-only: it may enter an update state. Staging storage is not proof of automatic rollback, and possession of the stock application image is not a full device backup.

If diagnostic firmware becomes justified, prefer a bounded RAM event buffer over altered protection behavior: capture timestamp, PV state transitions, retry counter, requested RUN/PV/DC values, shared permission/gate values and all fault words, with a tested readout that does not depend on the cloud's stale DP 133. Freeze/preserve the useful history before RUN recovery. Do not disable overcurrent/thermal protection, introduce aggressive automatic restarts, or assume a new DP will pass through the module/app without testing. Such instrumentation and its readout are **design proposals only**, not implemented. Design the eventual test to extract these observables in one daily failure opportunity.

At that checkpoint, the inspector self-test and all **12** firmware test methods passed. The following diagnostic-build work supersedes the earlier proposed-only status.

#### D1 diagnostic candidate and guarded uploader: local only

Historical build: superseded by the D2 rebuild below. The current uploader rejects D1; the installation command in this historical section is no longer current. Flashing remains paused.

**Controlling authorization, 2026-11-03:** the owner asked to try a custom build for tomorrow's failure, discussed possible unrecoverable charger failure and the absence of verified recovery, and explicitly accepted those risks. Preparing this diagnostic image and a controlled on-site OTA attempt is authorized. Opening the enclosure remains outside scope. The owner can return to the van; physical readiness has not yet been confirmed. No OTA-start, image transfer, flash or custom boot has been performed.

[tools/build_mcu_diagnostic.py](../tools/build_mcu_diagnostic.py) compiles [tools/mcu_diagnostic.c](../tools/mcu_diagnostic.c) using macOS clang's Cortex-M4 Thumb target. It rejects unresolved code relocations and unplaced allocated sections. The formatter uses stack-local storage, reads state, and calls the original string reporter. It does not allocate persistent RAM, modify protection thresholds, clear faults, request RUN changes or implement recovery.

- Candidate: private/F1000-Pro-MCU-1.5.3-diagnostic-D1.bin, **110,300 bytes**, mode 0600, SHA-256 `8f985eb3647983dd314f403391f3e785a21c7e411368e52cec2f7d3c8003b6b5`.
- The only original code change redirects the four-byte BL at `0x080195e2` from `0x0801a348` to appended code at `0x08022a70`. Payload: 938 bytes, padded to word alignment, ending below staging address `0x08024000`.
- Active/staging body lengths, their CRC-32/MPEG-2 values and the container-header CRC are recomputed. Version words and other header fields remain unchanged. The original stock image remains unchanged; this is still based on MCU 1.5.3, not a claimed official update.
- DP130 model name becomes a **164-byte `D1` snapshot**, replacing the usual `F1000pro v2` string. DP132 version and DP133 faults retain their original behavior. Model labels in Smart Life may therefore look unusual. This uses a normal reported datapoint, so connected cloud services may also receive diagnostic values.
- Fields, in order: start tick, RUN request, selector, DC flags, PV state, PV flags, PV fault, PV gate, PV mode, PV retry count, ALT fault, DC/system fault, PV voltage float bits, raw PV/DC requests, raw PV/DC mode requests, end tick. Raw values with incompletely established semantics remain labeled raw. `--decode 'D1:...'` on the builder prints the values and float voltage.
- This is a current-state snapshot, **not a ring buffer or overnight event history**. Reads are not atomic across interrupt activity; the start/end ticks expose the sampling span. Normal MCU scheduling and BLE/module reporting must remain responsive for useful observations.

**Freshness:** the unchanged MCU scheduler starts a full report when the force-report bit is set or its counter at `0x200030ac` is divisible by 3000. Full-report mode includes DP130 rather than requiring its old model value to change. Tests execute the periodic trigger and full-report selection twice with different ticks and observe two fresh D1 snapshots. This establishes repeated opportunities in the MCU code, not the real BLE refresh interval or behavior during tomorrow's failure. Post-installation acceptance requires advancing tick values over separate reads, not merely a cached D1 string.

**Uploader:** tools/ble_probe.swift now has explicit `--flash-diagnostic CREDENTIALS IMAGE --at-device`. It accepts only the candidate hash/size above and the existing pinned device/product identity. Ordinary status and datapoint-read modes cannot send OTA commands. It reuses captured authentication, sends MCU type 1, and retains metadata version 1.5.3. There is no cloud version mutation or automatic retry.

APK reply parsers and helpers now verify: big-endian metadata integers, first eight UTF-8 product bytes (`nejtlvjr`), whole-file MD5 and standard CRC-32, and big-endian chunk CRC-16 with initial `ffff` / polynomial `a001`. The uploader checks OTA version 3, MCU type/version, permission and `flag2 == 0` before metadata. Signature-required or unknown-extension replies stop without image transfer; checksums are not signatures. Resume length is bounded and prefix-CRC checked, accepted offset must match, every chunk waits for a correlated protocol ACK, and completion requires an explicit result ACK. Outbound packets respect ATT limits and CoreBluetooth backpressure. Unknown replies, rejection, disconnection or a 30-second request timeout stop the attempt. A successful transfer still does not establish bootloader acceptance or a working charger.

**Local validation:** all **17 firmware tests** pass, including image scope/CRC, staged candidate acceptance at the modeled receiver, exact 164-byte values, callee-saved registers/SP and non-stack RAM preservation, periodic reporting and fresh snapshots. Swift compilation and offline tests pass for metadata/checksums, fresh/partial/full resume, chunk sequencing, signature/version/type rejection, encrypted OTA exchange, interleaved report ACKs, response correlation and MTU fragmentation at 20/182/512 bytes. Flash/CRC/metadata hardware boundaries and the report sink remain stubbed in emulation. Actual stack headroom under interrupts, hardware programming, BLE OTA compatibility, image activation and recovery remain unverified.

Local rebuild/check commands (the output option refuses an existing file):

```sh
.venv/bin/python -m unittest discover -s tools -p test_mcu_firmware.py -v
.venv/bin/python tools/build_mcu_diagnostic.py
swiftc tools/ble_probe.swift -o /tmp/etaker-ble-probe -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist -Xlinker tools/ble-probe-info.plist
/tmp/etaker-ble-probe --self-test
```

**On-site procedure, not yet executed:** remain beside the powered charger, keep its supply stable, turn phone Bluetooth off to release the connection, and keep the Mac awake/in range. Do not switch RUN, reboot or disconnect power during transfer. From this workspace, the authorized attempt is:

```sh
/tmp/etaker-ble-probe --flash-diagnostic private/device-mobile.json private/F1000-Pro-MCU-1.5.3-diagnostic-D1.bin --at-device
```

Stop on any failure and retain the exact output; do not loop retries or assume a stock-image reflash is available after a failed boot. Following an explicit completion ACK and device reconnection, collect status:

```sh
umask 077
set -o pipefail
/tmp/etaker-ble-probe --read-status private/device-mobile.json | tee "private/diagnostic-$(date +%Y%m%d-%H%M%S).log"
```

Require D1, the expected unchanged version, advancing ticks over a later separate read, and basic charger operation before leaving the installation overnight. If reports are missing or stale, resolve that tonight rather than spending a full-day reproduction on an unverified readout. Tomorrow capture status **before any RUN toggle or restart**, while the failure is present, then preserve the normal RUN-recovery comparison. No always-on BLE host is needed; no unattended recovery fix is claimed.

#### Boot recovery investigation: strong GD32E50x-family fingerprint

**Latest scope, 2026-11-03:** the owner prioritized boot recovery, supplied their only existing internal photo, and requested continued offline identification. The photo does not expose readable MCU markings or identifiable debug pads. No further photo exists; do not repeatedly request one. No OTA-start or firmware transfer has occurred, and no enclosure opening or hardware probing has been authorized. The owner confirms the alternator input is wired to the starter battery and the LEDs commonly flash overnight; leave the wiring unchanged and do not insist on running the engine. Internal battery presence and the controller's actual supply path remain unverified.

**Identification result:** a strong software fingerprint for **GigaDevice GD32E50x**, not a confirmed exact chip/package. The original reset handler calls initialization at `0x08008e48`, which enables FPU access and configures an STM32F1-like clock map. Those shared features alone are not distinctive. The selected clock routine at `0x0801e8f4` adds the following more specific evidence:

| Firmware observation | Reference comparison |
| --- | --- |
| Internal-oscillator readiness, timeout `0x500`, flash wait count 4 at `0x40022000` | Matches the GD32E50x 180 MHz internal-oscillator setup pattern. |
| PLL mask `0xb7c3ffff`, value `0x40300000` at `0x40021004` | GD32 high-density-style multiplier bits select `RCU_PLL_MUL45`: nominal `(8 MHz / 2) * 45 = 180 MHz`. This is a configured target, not a measured clock. |
| PMU clock enable at `0x4002101c`, then bits 16 and 17 at `0x40007000`, each with a status wait at `0x40007004` | Matches the SDK's high-drive enable/switch handshake. |
| Flash erase addresses advance by `0x2000` in `0x08018718`; programming uses 32-bit stores | GD32E50x manual p.47 specifies 8 KiB pages and word programming. |
| Six halfword reads from `0x1ffff7e8` through `0x1ffff7f2` at `0x0800a622` | Matches the manual's 96-bit unique-ID region. A unique serial number is not an exact part number. |

The earlier GD32F30x lead shares register conventions, but its supplied clock setup does not explain the combination as closely as GD32E50x. The preserved SDK reference is from the [CommunityGD32Cores mirror](https://github.com/CommunityGD32Cores/GD32Firmware/blob/main/GD32E50x/CMSIS/GD/GD32E50x/Source/system_gd32e50x.c). This is an SDK-pattern comparison, not proof of an identical build or silicon identity. The GD32E50x manual describes a **Cortex-M33**; compiling the earlier diagnostic with a Cortex-M4 target did not identify the physical CPU. Neither the diagnostic binary nor its hash was changed during this investigation.

Added `test_gd32e50x_style_clock_configuration` to [tools/test_mcu_firmware.py](../tools/test_mcu_firmware.py). It executes the original routine with simulated oscillator/PLL/high-drive ready bits, checking exact final register values, the ordered high-drive writes, and SP restoration. All **18 firmware tests pass**. This tests the binary's configuration behavior, not real oscillators or actual recovery.

**Official documentation:** GD32E50x User Manual, version 2.2 listed on the [vendor download page](https://www.gd32mcu.com/en/download/6?kw=GD32E50), downloaded through its [English document endpoint](https://www.gd32mcu.com/download/down/document_id/249/path_type/1). Relevant PDF pages:

- **44:** factory bootloader selected with BOOT0=1 / BOOT1=0 at reset. The family manual lists USART0, USART1 or USB programming. This does not mean those signals are externally accessible or that the ETaker power button selects this mode.
- **45:** memory-density word at `0x1ffff7e0`, unique ID at `0x1ffff7e8`. No existing BLE memory-read interface has been identified; no device register was read in this investigation.
- **47-48:** 8 KiB flash pages; factory bootloader is in a separate information-memory region not erasable/programable by user code. HD/CL variants have different bootloader bases, so do not jump to a guessed address.
- **57:** low security protection blocks main-flash access from debugger/SRAM/bootloader contexts. Returning to unprotected mode **mass-erases main flash**. High protection disables debug and SRAM/bootloader boot and cannot be reversed. The charger's actual protection setting is unknown; do not attempt an unlock, option-byte change or erase to discover it.
- **197:** family-level SWD signals are PA13/SWDIO and PA14/SWCLK; debug is enabled by default at reset but can be disabled by application remapping. Board pads, package pins, wiring, reset access and effective protection are not established by the old photo.

**Two different bootloaders matter:** the chip's factory system-memory loader is separate from ETaker's startup/update logic in lower main flash. Our application starts at `0x08008000`; the downloaded package does not contain the lower 32 KiB, including boot metadata at `0x08004000`. Clearing security could erase ETaker's missing startup code, leaving the saved application image insufficient for restoration even if the factory loader itself survives.

**Recovery conclusion:** factory loader and SWD are now concrete, documented candidates conditional on the family match, physical access and protection state. There is still no verified closed-enclosure recovery or automatic rollback. The observed finalizer only writes Cortex-M AIRCR `0xe000ed0c` with the reset key/request `0x05fa0004` plus preserved priority-group bits; checksums followed by reset do not establish boot success. Bluetooth availability alone does not establish MCU reflash capability because the known update receiver is application code. The next meaningful recovery check requires exact chip identification and a non-destructive assessment of debug/boot access and protection, followed by a full backup where permitted. That would require a separate decision about opening the unit; do not deliberately corrupt firmware or mass-erase as a test.

#### Power-off and RUN inhibition investigation, 2026-11-03

**Latest live observation:** all LEDs were dark and a read-only BLE scan could not find the device. A roughly three-second power-button hold lit the LEDs, after which an authenticated status query returned RUN=true, MCU 1.5.3, alternator input 12.4 V, start threshold 13.0 V, solar input 0.1 V and fault string `202`. The fault may be cached. The session then aborted with `Unsupported JSON channel report or inner fragmentation`; the offending payload was not captured. A subsequent requested scan again found no device, and the owner reported dark LEDs. Earlier button activity makes spontaneous shutdown unproven. No RUN/configuration/reset/OTA write was sent. Resolve the shared report decoder and uncertain awake duration before attempting OTA.

**Offline result:** stock firmware contains a software low-power cycle that inhibits PV startup independently of requested RUN. Normal modeled wake clears that inhibition, but does not clear an existing DC/system fault latch. These are distinct mechanisms; neither is established as the overnight root cause.

- Main loop `0x0801995e..0x08019986` calls controller `0x0801f688` once per noticed SysTick change. With the previously verified nominal 1 ms tick, thresholds below are nominal times, not guaranteed elapsed-time deadlines; missed ticks are not replayed.
- `0x20003148` bit 0 is an inferred awake request. Activity checks at `0x0801f79e..0x0801f856` copy qualification bit 0 of `0x2000314c` into it and reset inactivity word `0x20003154`. Inputs include debounced input 0, ALT flags at `0x20002806` bits 1/4, PV flags at `0x2000469a` bit 1, and three DC-structure measurements above the float threshold at `0x200044cc`. Physical meanings of all measurements and flags remain incomplete.
- `0x0801f856..0x0801f8c4` clears only the awake-request bit and resets the inactivity counter at 60001 calls when ALT bit 4 is clear, or 300001 when set: nominally about one/five minutes if the counter accumulates. Other activity branches can reset the counter, so the longer branch's live reachability is not established. Requested RUN and the DC fault latch are unchanged in these branches.
- Halfword `0x200069fa` controls a four-state low-power cycle (`0x0801f8c4..0x0801fa00`). State 0 clears the low-power flags and selects state 1 if awake is false. State 1 switches the system-clock selector away from PLL, disables PLL and a peripheral clock, calls clock/tick helpers, then selects state 2. State 2 sets `0x2000314c` bit 6 and `0x20004598` bit 1; awake=true selects state 3. State 3 enables PLL, restores its selector/peripheral clock and clock/tick helpers, then selects state 0. Flag clearing happens on the next execution of state 0, not immediately on the transition. No `WFI` opcode was found in the application body; this is a clock-reduction path, not proven CPU power loss.
- **Direct charging link:** testing low-power bit 1 at `0x0801563c` branches to `0x08015722`, which sets PV gate `0x200046a2` to 1. The already tested PV startup routine requires gate 2. The analogous ALT gate is set to 1 at `0x08015618`. Thus low-power state can block converter startup even when requested RUN is still true.
- The controller also drives GPIO output index 3 according to system flags (`0x0801faa0..0x0801fadc`). Its table maps to GPIOC pin 9 (`0x40011000`, mask `0x200`). The physical load controlled by this pin is unknown; this does not prove why Bluetooth or LEDs disappear.
- Input 0 comes from a debounced, multiplexed GPIOC pin-14 read in `0x08016e4c`, exposed by `0x0801701c`. The controller generates event `0xf0` when held for exactly 3000 of its counter ticks (`0x0801fb70..0x0801fbac`), consistent with a long-press input. In normal mode, this event toggles requested RUN at `0x0801fc80` without setting the app command's bit-3 reset flag; special mode 1 instead sets bit 2. A separate event 1 sets the reset flag. Board-level identification as the power button remains inferred, not physically verified.
- Effective RUN bit 1 at `0x20003148` is recomputed at `0x0801fd28..0x0801fd6c` as requested RUN AND a zero DC fault latch. Wake activity does not reset that latch; an app RUN command can request its reset through the previously verified chain.

**Validation:** six additional tests in [tools/test_mcu_firmware.py](../tools/test_mcu_firmware.py) execute the actual stock instruction blocks: inactivity boundary cases, activity/qualification combinations, a full low-power/wake cycle with clear and pre-existing fault latches, PV gate inhibition, internal event behavior, and effective RUN gating. The cycle test stubs delay/peripheral-clock/core-clock/tick helpers and uses synthetic registers; it does not validate electrical transients, clock readiness, interrupts, other concurrently running firmware, or physical wake. In these tested paths sleep does not create the DC latch, an existing latch survives wake, and the separate low-power flag clears normally. Hardware effects could still produce a fault elsewhere.

**Diagnostic implication:** existing D1 includes DC flags, PV gate and fault words, but omits awake/system flags, inactivity and low-power state. Those newly identified observables are `0x20003148` (u8), `0x2000314c` (u8), `0x20003154` (u32), and `0x200069fa` (u16). The D1 payload, builder and uploader pin were not changed. A later diagnostic revision could distinguish missed wake from a retained fault more directly; no blind fault-clearing or sleep-disable patch is justified yet.

#### Shared fault-latch setters and reporting gap, 2026-11-03

The owner additionally reports that **alternator charging also fails in the morning until RUN is toggled**, not just solar. Morning alternator voltage was not supplied, so adequate source voltage is an assumption, not a measurement. This strengthens investigation of shared control paths but does not establish hardware versus software causation. All work in this section is offline; no device write or firmware-image change occurred.

**Verified reporting blind spot:** the ordinary fault-report routine checks DC latch bits 0, 2, 4 and 5, but skips bits **1 and 3** (`0x080197ba..0x080198a0`). Either skipped bit alone, or both together, makes the shared effective-RUN gate false but emits no new DP133 fault code. A PV fault takes priority over these DC faults. Tests execute the full normal fault-selection path and the effective-RUN calculation, with reporting transport stubbed. This establishes incomplete reporting in this path, not the actual morning latch value or absence of every possible diagnostic path.

**Latch setters:** `0x080143de..0x0801450e` runs when bit 27 of `0x2000458c` is set. The previously traced controller derives that bit from awake request AND startup-ready. Four threshold/hysteresis detector records are at DC-structure offsets `0x38`, `0x50`, `0x68`, `0x80`; helper `0x08011d3c` returns their active state. Each result is ORed into the outer DC latch at `0x2000455c`, so internal detector recovery does not clear the outer latch.

| Latch Bit | Measurement | Trip / Release With Runtime Flags Clear | Qualifying Trip / Release Counts | Normal DP133 |
| --- | --- | --- | --- | --- |
| 0 | abs(float `0x200044e4`) | >10 / <6 | >15000 / >40000 | 301 |
| 1 | same measurement | >20 / <6 | >20 / >100000 | No report |
| 2 | abs(float `0x200044e8`) | >15 / <5 | >10000 / >40000 | 302 |
| 3 | same measurement | >20 / <6 | >20 / >100000 | No report |
| 4 | float `0x200044f4` | >85, latched directly | Single evaluation | 801 |
| 5 | float `0x200044f8` | <-25, latched directly | Single evaluation | 802 |

Threshold records are initialized at `0x0801575e..0x080157b8`, then updated at `0x080147da..0x080148fa`. The table is for clear runtime flags, not every mode: DC status bit 4 selects alternative first-channel limits (45/41 and 50/41); the second-channel limits can depend on a PV setting and caps. The two sampled, offset-corrected channels are current-like quantities, but precise physical sensor mapping/units are not independently verified. They come from ADC indices 9 and 7, centered around `0x8000`, scaled, then corrected by offsets at `0x20004568` and `0x2000456c`. These conditions do not prove physical overcurrent rather than a measurement transient. The control routine is called at `0x08008c0a`; sample counts must not be treated as main-loop milliseconds.

**Sleep retention:** when bit 27 is clear, `0x08014510..0x08014556` disables control flags but neither services nor resets the four detector records. A modeled active detector therefore retains its recovery state across this disabled interval. On wake, it can report active and set the outer latch again even with a recovered measurement, until enough recovery samples have been processed. Tests demonstrate this with a synthetic short recovery count; a separate test uses actual initialization/runtime instructions to verify both fast detectors trip on sample 21 and internally release at recovery sample 100001. The outer latch remains set after release. This may be deliberate protection behavior; it is not by itself proof of an incorrect recovery policy or the overnight root cause.

**Corrections/refinements to wake interpretation:**

- The earlier "permission" bit, `0x2000314c` bit 0, appears to be startup-ready: `0x0801f764..0x0801f788` sets it after controller counter `0x200069fc` exceeds 2000. The counter increments at `0x0802034a`; nominally this is about two seconds. Ten inline stock-code cases verified the boundary and preservation of other bits. The modeled sleep/wake cycle preserves this bit.
- The wake comparator at `0x200044cc` is **not a fixed configured threshold**. At `0x08013ff2..0x0801400e` it is populated from ADC index 5 with scaling. Wake comparisons use other sampled measurements from ADC indices 3, 6 and 0 against that sampled reference. Exact board-level reference identity remains unresolved; do not equate this to the DP135 alternator 13 V charging threshold. This supersedes interpretations of the earlier "threshold" wording as a fixed setting.

**Outcome:** a concrete reporting defect is verified, and there is a software mechanism consistent with recovered inputs plus persistently blocked RUN. What originally sets the latch, whether it is set during the real failure, and whether that trigger is an electrical fault, sensor transient, missed wake or other software defect remain unknown. Preserve protections. D1 already exposes the raw latch, including the unreported bits; a future sleep-aware diagnostic revision remains useful. No diagnostic payload or uploader pin was changed.

#### D2 sleep-aware diagnostic rebuild, 2026-11-03

Rebuilt locally at the user's request after the shared sleep/RUN inhibition and unreported fault-latch findings. **Not flashed; not a charging fix.** No charger connection, OTA start, setting change, or protection bypass occurred.

- Candidate: private/F1000-Pro-MCU-1.5.3-diagnostic-D2.bin, **111,200 bytes**, mode 0600, SHA-256 `f9d4f70edea9eeb0adbd76212602d0e0c7bb4bf54fa488b173aa86b2b9d29146`.
- Payload: 1,840 bytes appended at `0x08022a70`, below staging at `0x08024000`. The only original application instruction change remains the four-byte model-report call at `0x080195e2`. Header lengths/checksums are updated; version words, charging/protection logic and OTA receiver are unchanged.
- DP130 now carries `D2` plus 34 colon-separated lowercase hexadecimal fields, using two digits per source byte: **242 bytes**, below the model's verified 255-byte maximum. The original reporter adds four DP bytes and seven serial-frame bytes, yielding a **253-byte frame**. DP132 and DP133 retain original behavior.
- Retains D1's RUN request, DC flags/latch, PV state/flags/fault/gate/mode/retry, ALT fault, PV voltage, raw requests and start/end ticks. Adds awake/effective-RUN flags, startup/system flags, inactivity count, low-power state, both fast-detector counters/states, ALT flags/gate, four wake-comparison ADC values and both fault-detector input values.
- The exact ordered name/address/width list is `FIELDS` in [tools/build_mcu_diagnostic.py](../tools/build_mcu_diagnostic.py). `--decode 'D2:...'` returns raw values, float interpretations, set DC-fault bit indices and derived wake/RUN/startup/inhibit flags. Strict legacy `D1` decoding remains supported. ADC physical mappings and units are not all established; the wake reference is sampled ADC5, not the configured alternator start threshold.

This remains a **current-state snapshot, not an overnight event log**. Reads are sequential and non-atomic; start/end ticks bound the nominal sampling interval but do not prove consistency between individual fields. It can distinguish sampled low-power inhibition from a retained latch, but cannot establish the original cause of a transient that has already disappeared. It does not clear faults, disable sleep, toggle RUN, change thresholds, or implement unattended recovery. DP130 replaces the model label and may be forwarded to the cloud like any ordinary reported datapoint.

Validation: **29 MCU tests passed**. These cover original instruction scope, CRC/staging acceptance, actual compiled payload reads with uniform and distinct address values, ABI/stack-write constraints, repeated full-report refresh, schema size, strict D1/D2 decoding, and original reporter/packing/checksum execution with only the final hardware send stubbed. The serialized D2 frame and original disabled-report path both pass. Original stock and saved D1 hashes remain unchanged. Swift compilation and all offline protocol/OTA self-tests passed; stock and D1 are rejected before credentials/Bluetooth by the uploader's new exact D2 hash/size pin. Editor diagnostics are clear.

**Deployment remains paused:** the existing live BLE error `Unsupported JSON channel report or inner fragmentation` is unresolved, awake/power stability is unverified, and bootloader recovery is not established. The uploader pin was updated, not its report parser or protocol guards. Local emulation does not verify MCU hardware boot, actual runtime stack headroom, BLE delivery/freshness, or charger operation. Before committing a full-day overnight reproduction, a later authorized installation still needs fresh D2 reads with advancing ticks and basic charger checks. Capture the stuck state before RUN toggling or restarting; no continuously running BLE host is required by this snapshot design.

#### Live D2 preflight and empty-query correction, 2026-12-03

User is at the van and confirmed charger LEDs on, secure power connections, and phone Bluetooth off. D2 hash remains `f9d4f70edea9eeb0adbd76212602d0e0c7bb4bf54fa488b173aa86b2b9d29146`. No OTA or RUN command has been sent during this preflight.

The read-only probe now includes at most 256 bytes of a rejected report in its error, only after session decryption/CRC validation and only outside OTA mode. Authentication traffic is not captured. All existing framing and failure behavior remain intact.

First read, private/ble-preflight-20261203-155105.log, captured a valid 68-byte channel report with `{"dps":{},"type":"query","BLE_CHAN_INFO":{"R_SN":1,"FLAG":2}}`. The decoder previously rejected all empty datapoint maps. It now accepts them only when explicitly marked as a query, acknowledges the original channel length, and does not count them as received datapoints or successful targeted reads. Exact captured-response and acknowledgment tests pass; untyped empty reports remain rejected.

Second read, private/ble-preflight-20261203-155150.log, completed normally with 37 reported values following the empty query. MCU version `1.5.3`, RUN true, alternator 14.5-14.6 V, PV 32.4-32.7 V, and reported charging/output power zero. This verifies live handling of the empty query plus subsequent updates, not the cause of absent charging or long-term power stability. The earlier `Unsupported JSON channel report or inner fragmentation` error did not recur and its original payload remains unknown; this correction must not be described as proof that every report variant is supported.

Swift compilation, all offline self-tests, and editor diagnostics pass. D2 itself is unchanged and uninstalled at this point. Boot recovery remains unverified; proceeding with OTA would still carry both recovery risk and uncertainty about the unreproduced report variant.

#### First controlled D2 OTA attempt: start unacknowledged, 2026-12-03

After the preflight, the user explicitly selected **Start the D2 upload**, acknowledging the remaining report-format and recovery uncertainty. The single attempt is recorded in private/ble-d2-upload-20261203-155327.log.

Existing-binding login succeeded. The uploader sent the code-12 MCU OTA-start request with one-byte type `1`, continued decoding/acknowledging ordinary datapoint reports, but received no OTA-start reply. Its acknowledgment timeout stopped the attempt and disconnected without retry. **No metadata, offset request, firmware chunks, or finalization command were sent. D2 was not installed.** The earlier fragmentation error was not observed during this attempt.

One read-only follow-up, private/ble-post-attempt-20261203-155420.log, completed with 51 values: model `F1000pro v2`, MCU `1.5.3`, RUN true, input voltages still present, and zero reported charging/output power. This confirms continued communication, not successful charging or that the start request had no internal side effects. No RUN toggle, reset, power cycle, or further OTA attempt was performed.

The extracted app's `bqddbpd.requestOTA()` likewise constructs command 12 with a one-byte `otaV2DataModel.pppbppp()` type and session encryption. That narrow check does not explain the missing reply or establish every app prerequisite. Further work must identify why OTA start is unacknowledged before another device attempt; do not substitute different types, relax acknowledgment checks, or change charger settings speculatively. The empty-query decoder fix remains validated, while the older unreproduced report variant and boot recovery remain unresolved.

#### Capability checks and second Bluetooth attempt, 2026-12-03

Between attempts, two device-info-only reads and local app-code inspection checked the OTA prerequisites. The app's generic packet builder agrees with our command/type, zero padding, CRC placement and outer protocol version by source inspection. Its base OTA method sets a 15-second timeout; the first attempt waited 30 seconds. This does not establish that this charger implements the generic BLE OTA path.

The bounded 4.8 capability parser added to tools/ble_probe.swift follows the extracted `DeviceInfoRep` and `ThingBleUtil` methods; synthetic offset/channel, malformed-length and existing offline tests pass. It omits authentication bytes and identifier fields. private/ble-ota-capabilities-20261203-160512.log reports module/MCU info fields `0.0.0`, flag2 `06`, capability `080120`, `bootOTASupported=false`, `bootOTAActive=false`, `offlineUpgrade=false`, optional `otaChannels=[]`, and `combosHex=0f`. The zero info fields are distinct from DP132's actual reported version `1.5.3`. The app's advertised boot-preparation condition is therefore absent; do not send that command speculatively. The empty channel list does not prove BLE OTA impossible.

Combination flags `0f` advertise Wi-Fi scanning, activation-status, log and network-capability queries, not a different OTA branch in the inspected wrapper. The manual confirms Wi-Fi hardware. The user authorized trying Wi-Fi and has router/van Wi-Fi available, but currently uses Bluetooth only and is unsure of the existing-device setup option. A read-only Mac scan found 30 networks, 28 readable names, and no obvious charger-name/vendor candidate; no network was joined or changed. Wi-Fi provisioning and a Wi-Fi custom-update path remain unverified. Preserve pairing and enter network passwords only directly in the app, not chat.

The user then explicitly requested **one more Bluetooth upgrade attempt** and confirmed phone Bluetooth off, charger LEDs on, and secure power. D2's exact hash and the compiled uploader's offline tests were rechecked successfully. The second attempt is private/ble-d2-retry-20261203-161106.log: login succeeded, code-12 OTA start was sent, and ordinary reports included stock model `F1000pro v2` and DP132 `1.5.3`. No OTA-start acknowledgment arrived. CoreBluetooth disconnected with error code 6, `The connection has timed out unexpectedly`, before an OTA acknowledgment-timeout message. **No metadata, firmware bytes, or finalization command were sent; D2 remains uninstalled.** No third attempt was made.

One read-only follow-up, private/ble-post-retry-20261203-161122.log, reconnected and completed with 24 values. This establishes continued communication, not complete status, normal charging, or absence of internal side effects. DP132 was not returned in that follow-up; its `1.5.3` value above was observed during the retry. The follow-up included PV raw voltage 126 and PV power 0, with ALT power raw values alternating 0/1; do not claim charging recovered. No RUN toggle, reset, power cycle, or Wi-Fi provisioning was performed by the tool.

#### Third explicitly requested Bluetooth attempt, 2026-12-03

The user requested one more attempt. private/ble-d2-attempt3-20261203-161300.log records successful login and a code-12 OTA-start request, ordinary datapoint reports, then CoreBluetooth error 6 (`The connection has timed out unexpectedly`). No OTA-start acknowledgment, metadata, firmware chunks, or finalization occurred. D2 remains uninstalled. No fourth attempt was made.

The single read-only follow-up, private/ble-post-attempt3-20261203-161330.log, connected, authenticated and received status-request acceptance, but only an empty query response (`dps:{}`). It ended with `Session login/status collection incomplete; no retry`. Bluetooth connectivity is verified; fresh MCU status and charging operation are not. During the upload attempt, DP132 was `1.5.3`, DP105 was 127 and DP135 was 135; these were observations, not settings written by the tool. No RUN toggle, reset, power cycle, or network change was performed.

#### App uninformative; read-only network queries, 2026-12-03

The user reports that the app has no useful information. Stop requesting additional settings screenshots as a prerequisite. The user also reports having toggled the charger out of RUN mode, which may be relevant to earlier sparse datapoints; causality and exact timing are unverified. Do not interpret an empty query alone as a newly induced MCU fault or change RUN back automatically.

Added two isolated read-only modes to tools/ble_probe.swift, using the saved app implementation. `--read-wifi-info` sends empty command 26 after bound login under session security flag 15 (`fetchWifiDevInfoRet`, `getWifiActivatorFlag` for connect type 0). Its bounded parser prints selected version/channel/module-online fields and skips identifiers and arbitrary optional values; the module-online field is not independently proven to mean router/Internet connectivity. `--read-network-info` sends command `0x801e` with type 10 and exact JSON `{"reqType":"get_multi_net"}`, as constructed by `OptimizationBleWifiActivator`. Network replies under inner command 10 are accepted only in this mode; output contains selected binary capability flags and field names, not arbitrary values. Neither mode permits OTA or provisioning commands, and ordinary datapoints alone cannot satisfy query completion.

Swift compilation and all offline tests pass, including exact request bytes, mode isolation, sanitized output, bounded Wi-Fi fields, query acceptance versus actual data, reply sequencing and existing status/OTA behavior. One synthetic identifier initially had 17 bytes in a 16-byte slot, shifting the fixture; correcting the fixture resolved the test failure. Editor diagnostics are clear. These checks do not prove live support for either query.

After the user confirmed phone Bluetooth off, one legacy query was sent: private/ble-wifi-info-20261203-161831.log. Login succeeded and ordinary datapoints arrived, but there was no command-26 reply before CoreBluetooth error 6. One newer capability query followed: private/ble-network-info-20261203-162201.log. Login succeeded and DP135 arrived, but no type-10 acknowledgment or capability reply was observed; collection ended incomplete. No retry of either query, fourth OTA attempt, RUN write, reset, pairing change, password submission, or Wi-Fi provisioning occurred. D2 remains uninstalled. Wi-Fi setup and custom update transport are still unverified; do not treat the generic capability flags as proof of a usable provisioning or flashing route.

#### Router connection and LAN access blocker, 2026-12-03

The user reports Smart Life now shows the router connected to the current Wi-Fi network. The Mac has `<computer-ip>` on `en0`, with gateway `<router-ip>`. Its ARP cache maps `<charger-ip>` to `<mac-address>`, matching the previously recorded charger MAC. Two `nc -vz -G 3 <charger-ip> 6668` checks succeeded. This establishes TCP reachability of the matching-MAC candidate, not an authenticated device identity or an available custom OTA route. The Wi-Fi SSID command reported no association despite the address, route and TCP results; do not infer disconnection from that command alone.

Pinned and installed `tinytuya==1.21.2` in the existing Python 3.14 virtual environment; its import, version and relevant API signatures were verified. An eight-second discovery with polling and force-scanning disabled received no matching advertisement; Python's broadcast send to `255.255.255.255:7000` failed with errno 65. A subsequent single, directly addressed discovery request using TinyTuya's existing packet builder received no identity reply during eight seconds of listening. No credentials were used for discovery, and unrelated device data was not displayed.

One bounded protocol-3.3 `DP_QUERY` test used the saved identity and local key without the status helper's automatic payload fallback. It returned TinyTuya error 901, `Network Error: Unable to Connect`, not an authentication rejection. A separate plain Python socket connection to the same endpoint produced `OSError errno 65: No route to host`, while the repeated native `nc` check succeeded. This points to process-specific Mac-side access restrictions; the exact permission or policy cause is not yet verified. Check macOS Local Network permissions before additional requests. Protocol 3.3 was only a hypothesis, not discovered support; neither LAN protocol version nor saved-key validity has been established.

The owner then ran the same virtual environment's plain Python socket test in macOS Terminal outside VS Code and reports `Connected`. This establishes that this Python executable can reach the endpoint in the external-terminal context, while the VS Code execution context failed. The precise macOS permission or policy responsible remains unidentified. Port forwarding is not needed for a direct LAN connection. Continue read-only discovery from the working external terminal; do not treat this TCP-only result as authentication or firmware-update support.

External-terminal discovery subsequently succeeded; private/lan-discovery.log advertises `<charger-ip>`, protocol `3.5`, and device ID `<device-id>`. That ID differs from the saved `<old-device-id>`. Re-pairing may have created a new record, but the advertisement alone does not authenticate hardware identity. Do not apply the old keys or silently retarget the existing BLE/firmware tools. Automatic updates being disabled on the old cloud record does not establish their setting on this newly advertised record.

Added `--lan-pairing` to tools/get_mobile_credentials.py: one login and one lookup pinned to the newly advertised ID, still requiring the original hardware UUID and product ID, plus both valid keys. It exclusively creates `private/device-mobile-lan.json` with mode 0600, retaining all old credential files and default identity guards. Account prompts use stderr and the password remains hidden in the terminal, allowing sanitized stdout to be saved without hiding prompts. Nine focused tests pass, including new-ID targeting, original-identity rejection, hardware/key mismatches, exclusive output, no secret output, and legacy behavior. No LAN status or update command is part of this mode.

The first live lookup returned `TuyaMobileInvalidAuth`; the owner subsequently confirmed they had used developer-account credentials instead of the Smart Life app account. After retrying with the app account, private/lan-credentials.log reports successful identity verification and separate key-file creation. An offline check verified the saved new device ID, original UUID/product ID, two valid key lengths, and mode 0600 without displaying keys. TinyTuya 3.5 generates command 16 (`DP_QUERY_NEW`) with `{}` for a status query; this was checked using a dummy key with no network connection. Authenticated LAN status is still pending execution from the working external terminal. No update support or new-record automatic-update setting has been verified.

No RUN, reset, provisioning, cloud-version, OTA, or other settings writes occurred. Historical credentials were neither replaced nor displayed. D2 remains uninstalled, with no fourth Bluetooth OTA attempt. A working TCP port alone does not demonstrate a Wi-Fi firmware-update mechanism.

#### Authenticated LAN status and Wi-Fi OTA boundary, 2026-12-03

The first external-terminal LAN query returned error 905 with no datapoints. TinyTuya 1.21.2 maps this to `Network Error: Device Unreachable`; its connection setup can return it after a timeout. The owner then found the charger powered off, possibly from inactivity; the shutdown cause was not verified. After normal power-on and repeating the same read-only query, private/lan-status.log contains 34 datapoints and no error. This verifies authenticated Tuya LAN 3.5 status access at `<charger-ip>` using the separately retrieved new-record local key. The unsuccessful attempt does not demonstrate a key rejection.

The successful report includes RUN/DP127 `true`, model/DP130 `F1000pro v2`, DP131 `2.1.0`, and MCU/DP132 `1.5.3`. DP105 is raw `123`, DP111 raw `121`, DP135 raw `135`; DP106, DP112, DP125 and DP126 are zero. DP133 is absent, not an all-clear fault report. No D2 snapshot or firmware transfer occurred. The attempted staged diagnostic script was interrupted before creation and was verified absent; it was not used for this successful query.

Offline APK tracing followed `ty50` (`WifiOtaUseCase`) through `ThingOtaPlugin.newOTAInstance`, concrete `qqbddbq.startOta()`/`pdqppqb()`, the `dppqddd` model, and `dpdbddb` API methods. The examined start branches consult cloud firmware inventory and invoke `thing.m.device.upgrade.confirm` or legacy `s.m.upgrade.confirm`. Their request builders use device identifiers and, in the newer API, a firmware type; they do not accept a caller-supplied binary or download URL. No cloud-confirmation call was executed. Triggering these calls would not establish that D2 could be delivered, and must not be presented as a custom LAN upload route. This establishes the traced app mechanism, not the absence of every possible undocumented device mechanism. Custom Wi-Fi delivery remains unverified and D2 remains uninstalled.

Extended tools/DexReferences.java with an optional `--implementations` mode to resolve the owning interfaces without decompiling unrelated code. Executing it against the saved APK found exactly one `IThingOtaPlugin` implementation (`ThingOtaPlugin`) and one exact `IThingOta` implementation (`qqbddbq`). The newly extracted classes are retained under `private/smartlife-ota/` for offline analysis. These operations did not contact the charger or cloud.

#### Direct LAN MCU OTA reference and guarded uploader, 2026-12-03

[UnTuyaOS3's sender](https://github.com/tuya-cloudcutter/UnTuyaOS3/blob/main/scripts/ap-ota.py) identifies LAN OTA commands START `0x1a`, DATA `0x1b`, FINISH `0x1c`. Its AP setup overwrites pairing; that setup was **not run or incorporated**. The new uploader authenticates with the existing paired local key instead.

A public BK7231N 3.1.28 dump in [FlashDumps](https://github.com/openshwprojects/FlashDumps/tree/main/IoT/BK7231N), filename `Tuya_10-Gang_(schemaID-eh2z5o)_key83r5jq9qqeaxt_ni2ztksbndubd9rf_duxrsjsndmmkuyy2_TuyaMCU_CB3S_3.1.28.bin`, matches our main firmware key and application version. Its decoded application is retained in private/bk7231n-3.1.28-reference-app.bin, SHA256 `51077a982c4a0daebbd6c13f9fec0f764e27f952d1989a3b1a9e759ce2e97435`, 972736 bytes. It identifies SDK 3.11.12; this is a reference build, **not a verified readback of our charger**. Full-dump configuration/credentials were not copied into the workspace or printed.

Six passing [reference instruction tests](../tools/test_lan_ota_reference.py) execute the real parser, MCU routing, and cryptographic instructions under Unicorn with mocked hardware boundaries. Channel 9 bypasses the channel-0 module handler and reaches the registered MCU callback: serial command `0x0a`, four-byte big-endian file length, followed by the MCU data/completion callbacks only if serial start succeeds. The parser's success return alone does not prove serial acceptance. The activation field `secKey`, not `localKey` or the negotiated session key, supplies the firmware HMAC key. The HMAC input is the uppercase ASCII SHA256 hex digest of the entire image. The tests exercise distinct dummy local/security keys and the actual HMAC routine.

[tools/lan_ota.py](../tools/lan_ota.py) provides `check`, `upload --at-device`, and `verify`. It pins the new pairing ID/UUID/product, both key lengths, D2 SHA256 `f9d4f70edea9eeb0adbd76212602d0e0c7bb4bf54fa488b173aa86b2b9d29146`, and 111200-byte length. It sends one channel-9 start with version `1.5.3` only after a fresh matching model/version report. It reuses TinyTuya LAN 3.5 authentication and AES-GCM packing, without adding a protocol-version prefix to OTA payloads. Incoming framing is bounded and authenticated. Device-requested chunks must be contiguous, positive-length, at most 65536 bytes, and within the pinned image. Empty acknowledgments do not count as acceptance or extend the deadline; duplicates, gaps, errors, disconnects, and timeouts stop without automatic restart/resume. There are no RUN, settings, pairing, cloud-version, or module-firmware writes.

Validation: 15 uploader tests pass, including real TinyTuya session negotiation against a fragmented in-memory socket, raw OTA framing, wrong identity/image refusal, partial status assembly, failed authentication/preflight, empty ACKs, malformed/authentication-failed packets, incorrect chunk requests, premature finish, timeout/no-retry, and strict D2 decoding. Offline `check` also passed against the actual local credentials and image. Six reference tests passed separately. These do not establish hardware flashing, boot, or recovery safety.

Owner-supervised upload must run in **external macOS Terminal**, where this interpreter's LAN access was verified. Close Smart Life, keep stable power, remain nearby, and avoid cable/power changes during the operation. This is a diagnostic-only image, not a charging-fault fix. Recovery/rollback remains unverified. No live LAN OTA start or image bytes have been sent as of this entry.

```sh
umask 077 && ./.venv/bin/python -u ./tools/lan_ota.py upload --at-device > ./private/lan-d2-upload-$(date +%Y%m%d-%H%M%S).log 2>&1
```

Keep the log even if the command stops. Do not repeat the upload automatically. A FINISH frame after all bytes is only a transport observation: its payload is not interpreted as MCU success, and it is not proof of installation. After reviewing the upload log and allowing normal restart, separately run:

```sh
umask 077 && ./.venv/bin/python -u ./tools/lan_ota.py verify > ./private/lan-d2-verify-$(date +%Y%m%d-%H%M%S).log 2>&1
```

Verification reconnects and requires a strict, fresh D2 snapshot on DP130; unchanged version DP132 `1.5.3` alone is not evidence. Failure/absence of that snapshot leaves installation unverified and does not authorize another upload. Automatic-update settings on the new cloud record remain unverified.

#### Post-upload evidence and D3 candidate, 2026-12-03

**Do not upload the existing D2 or D3 images again.** Offline execution confirms that their long model report overwrites a live firmware status byte. The D2/D3 upload commands below are historical records, not recommendations to reuse these builds. D4 has now been transferred; activation remains unverified. See its separate deployment section below.

The D2 LAN upload sent all 111200 bytes and received FINISH. Subsequent operation is user-confirmed, but activation is not. After correcting the Bluetooth binary `0x8006` decoder, the complete status read returned the stock model, input 14.3 V, start threshold 13.5 V, RUN/alternator/DC enabled, and DC output 0 V / 0 W. Fault `202` may be stale.

In the matching public wireless reference, targeted Bluetooth command-3 queries return cached datapoints. An empty ID list additionally invokes the user-query callback; its mode/busy guards can prevent serial command 8 from being sent. In the actual downloaded MCU image, command 8 sets the full-report flag through `0x08011598 -> 0x080096ac`. One 75-second all-status observation still returned no D2. The actual serial request and its receipt were not observed; this was not a proven force-report or flash readback.

After the trial extension, Tuya's v2.1 status-log endpoint returned post-upload `product_model` reports at 17:26:37 and 17:35:33 PST, both `F1000pro v2`. The v2.0 log endpoint returned parameter errors. MCU channel 9 progress returned `progress: 0, upgrade_status: 0`; that status is not defined as success/failure in the displayed documentation. The owner's update-information response still lists MCU 1.5.3, which D2 intentionally preserves. These observations favor D2 not running but do not distinguish failed activation from failed diagnostic reporting.

The user explicitly requires software-only work: no opening, probes, physical readback, unlocking, or erasing. They requested a new LAN build and then specifically requested **D3 plus the diagnostic information, without the F1000pro prefix**. The earlier, local-only short-marker proposal is abandoned and its uploader option has been removed. No short-marker image was uploaded.

- Candidate: private/F1000-Pro-MCU-1.5.3-diagnostic-D3.bin, 111200 bytes, SHA-256 `9eb60a07227affd4647e08af99f6ecaf2b68bc6d34821cd3872d3273dfd5e0bc`.
- DP130 reports `D3:` followed by the same 34 hexadecimal fields as D2: 242 bytes total, below the model's 255-byte maximum. This retains the full diagnostic payload rather than isolating long-report behavior with a short marker.
- Charging/protection logic, firmware version 1.5.3, and undocumented boot-version words remain unchanged. Version-based boot rejection remains an unresolved possibility, not a reason to guess new header values.
- Builder and uploader use explicit `--build D3`; default D2 behavior remains. D2 rebuild hash is unchanged. The D3 image has its own strict hash pin, and verification rejects stock, D2, short-marker, and malformed D3 reports.
- Focused MCU emulation emits correctly sized D2 and D3 snapshots with advancing ticks. All 17 LAN uploader tests, image CRC/length checks, offline D3 identity/hash preflight, and editor diagnostics pass. These are local checks, not device activation evidence.

**D3 upload completed; activation remains unverified.** The owner ran the following command once from macOS Terminal. It is recorded here for provenance, not as an instruction to repeat:

```sh
umask 077 && ./.venv/bin/python -u ./tools/lan_ota.py upload --build D3 --at-device > ./private/lan-d3-upload-$(date +%Y%m%d-%H%M%S).log 2>&1
```

The D3 upload log records all 111200 bytes followed by FINISH. The owner reports the device went dark, then resumed charging the Bluetti after a normal power-button turn-on. Going dark does not identify which reset or activation path ran.

One post-upload Bluetooth capture returned cached DP130 `F1000pro v2` and then live power/voltage updates, including output power around 430 W initially. No D3 snapshot appeared. The capture ended at its message limit (exit 10), before the requested 75-second window; it was not a completed full-duration observation. Live measurements establish an operating reporting path, not freshness of the cached model or flash contents. No further upload, restart, or setting write was performed.

#### Why transfer success does not establish installation

The original MCU OTA callback at `0x0801a4a8` calls finalizer `0x08010f8c` for a zero-length final packet, then unconditionally returns `1` at `0x0801a4f0`. The finalizer checks the staged-body CRC and metadata CRC, requesting reset through `0x08009068` only if both match. Otherwise it returns silently. A focused offline emulation of the original callback returned `1` in all three cases: valid D3 staging, corrupted staged body, and corrupted metadata. Only the valid case requested reset. Hardware CRC and reset were intercepted, so this demonstrates software control flow, not an actual device CRC failure.

The receiver's commit path at `0x0801d598` copies existing metadata, replaces descriptor bytes `0x30..0x57` from the incoming header, recomputes metadata CRC, and calls writer `0x08008fcc` at `0x0801d5fc` without checking its return. The writer calls the lower-level flash writer at `0x08009018`; neither this commit path nor the finalizer establishes successful bootloader activation. The inspected path copies the version-like word at `0x3c` without comparing versions. Bootloader version/copy policy remains unknown because the downloaded image does not include that code. Existing receiver emulation models successful flash writes and cannot establish physical erase/program success.

These findings explain how positive transport/callback results can coexist with failed installation, but do not diagnose the D2/D3 outcome. A valid D3 snapshot would establish the distinct report identity; advancing ticks across reports would establish freshness. No charging fix or native safety/rollback guarantee is implied. No further OTA attempt is authorized.

Follow-up offline checks establish that the MCU OTA-start handler at `0x0801159e` selects size code zero, setting the packet size to 256 bytes at `0x080115ba`. The existing receiver test now also feeds diagnostic data in 256-byte chunks; exact staged bytes, write totals, and metadata CRC assertions pass. This rules out that chunk size as a failure in the modeled receiver, not physical flash programming or bootloader activation.

The Bluetooth reader had a separate observation bug: long reads increased the outbound sequence allowance but retained a 64-message receive limit. Long read-only sessions now allow 512 incoming messages with sufficient acknowledgment capacity; short reads and OTA limits remain unchanged. Offline checks cover all-status and targeted long reads, acknowledgment generation through the limit, and rejection beyond it. Compilation and self-tests pass. One corrected read attempt could not find the peripheral and exited 7 without connecting. The corrected full-duration observation has therefore not occurred; this is not evidence that the unit powered off or that D3 failed to boot. No retry or new upload was performed.

The owner subsequently explained that the car had been turned off and back on, then confirmed the charger lights returned. A separate 75-second read completed normally (exit 0, 69 datapoint values), still without D3. Its initial cached report contains stock model text, RUN enabled, alternator 14.2 V versus a 13.5 V start threshold, and output 0 V / 0 W; later reports include changing PV voltage and PV settings. No fresh power update superseded those initial values. No RUN, reset, clock, settings, or OTA writes were sent.

#### Confirmed diagnostic reporting defect

The native string reporter at `0x0801a348` builds its serial frame in global memory starting at `0x20007108`. A live module-status byte at `0x2000713f` is only 55 bytes beyond that start: serial command 3 stores the received status there at `0x080114d2`, initialization writes `0xff`, and getter `0x0801a544` reads it. D2/D3 produce 253-byte frames that cross this state byte. The original model produces a 22-byte frame.

A focused execution of the actual stock, D2, and saved D3 reporting paths initialized that byte to `0x04` and intercepted only the final hardware-transmit call. Stock preserved `0x04`; both diagnostic builds changed it to `0x30` (ASCII `0`). This is confirmed diagnostic-induced state corruption in emulation, not merely a suspected schema-length limit. The earlier frame test incorrectly permitted writes throughout the generated 253-byte frame without checking whether that region belonged to the original buffer. A replacement must construct the complete report in independently owned storage, preserve adjacent globals and the reporting-disable gate, and verify real stack requirements before deployment. Merely enlarging a test's permitted write range is not a fix.

The UART path itself accepts lengths up to 512 bytes, copies into its separate DMA buffer at `0x20006c12`, and is initialized at 115200 baud (`0x080212e4`). A 253-byte 8N1 frame takes about 22 ms on the wire. The fixed-loop DMA timeout is not calibrated to hardware timing by these checks; no timing fault was established. The memory overwrite does not by itself prove why no D3 reached Bluetooth, nor whether either diagnostic image activated. Existing images and backups remain unchanged; no new candidate or upload was made.

An expanded offline D3 receiver experiment also executed the original flash word-copy loops and metadata writer rather than replacing them with bulk memory copies. With modeled successful erase/program operations, 256-byte packets produced exact staged bytes, 14 staging-page erases, valid committed metadata, and one reset request. Rejecting the first programming word yielded no metadata commit and no reset, while every data/final callback still returned `1`. The writer at `0x08018a98` ignores per-word programming results and returns zero. This confirms another silent-error path but not an actual hardware failure. Stock and D3 occupy the same number of 8 KiB pages; bootloader copy/version policy remains unavailable.

#### Corrected D4, explicitly requested version 1.5.4

The owner requested a corrected build and one deployment, then explicitly required version **1.5.4**. The resulting local image is private/F1000-Pro-MCU-1.5.4-diagnostic-D4.bin, 111268 bytes, SHA-256 `3a615c1c0d23c8ec60400c86ee1c0cf72fbd1ed9726e30a6fbdeb84992dd187a`. Its 1908-byte payload begins at `0x08022a70`. The sole stock `1.5.3` literal at `0x08022996`, referenced by version-report and product-information code, becomes `1.5.4`; OTA metadata also advertises `1.5.4`. Undocumented boot-header words `0x153`/`0x154` are deliberately unchanged, so no bootloader-version acceptance claim is made. Body lengths and CRCs are recomputed.

D4 keeps the 34-field, 242-byte `D4:` report but constructs its entire 253-byte serial frame in stack-owned storage. It bypasses the undersized global frame buffer and calls the existing UART routine `0x08018610`, which copies into its separate DMA buffer. The original reporting-disable condition (`0x2000692d == 1`) is preserved, and transmission failure is propagated. No charging, wake, protection, RUN, or fault-clear logic changes. Original, D2, and D3 image files remain unchanged; rebuilding D2/D3 reproduces their exact historical hashes.

Focused checks pass for packet bytes/checksum, disable values 0/1/2, transmit success/failure, all 34 fields with nonzero values, advancing ticks, callee-saved registers, and preservation of non-stack RAM except the intended DMA buffer. The real UART buffer-copy path runs from initial stack `0x20008140` minus known caller frames (main 24, controller 112, reporter 40 bytes); the modeled total stack use is bounded below 768 bytes without reaching live globals below `0x20007140`. UART-ready/completion are modeled, so interrupt nesting and physical timing remain unverified. D4 also passes the existing 256-byte receiver staging/CRC test. These are local checks, not native activation or a recovery guarantee.

The LAN uploader defaults to D4, pins its exact size/hash, and rejects D2/D3 upload mode before connecting. Legacy read-only modes remain available. All 19 uploader tests passed; the final asynchronous D4 marker/version adjustment passed its two focused checks after an indentation fix. Actual offline identity/hash preflight passed. D4 verification waits up to 75 seconds / 512 frames for both a strict `D4:` snapshot and DP132 `1.5.4`; these can arrive separately.

**D4 transfer completed; activation unverified.** The owner executed the following once from external macOS Terminal. It is recorded for provenance, not as an instruction to repeat:

```sh
umask 077 && ./.venv/bin/python -u ./tools/lan_ota.py upload --build D4 --at-device > ./private/lan-d4-upload-$(date +%Y%m%d-%H%M%S).log 2>&1
```

The D4 upload log confirms all 111268 bytes sent followed by FINISH. The owner initially reported lights off, then explicitly confirmed that the lights returned **on their own**, without a power-button press. This supersedes the pending-startup observation; it does not prove a successful MCU reboot or installation.

One subsequent 75-second read-only BLE capture completed normally with 41 datapoint values. Its initial 35-value snapshot reports DP130 `F1000pro v2`, DP131 `2.1.0`, and DP132 `1.5.3`. The only later datapoints are two sets of DP107 `true`, DP108 `PV_CHG`, and DP109 `12V`. There is **no D4 marker or 1.5.4 report**. Initial alternator 14.2 V / 0 W, DC 0 V / 0 W, and fault `202` can be cached; no later power measurement establishes current charging. D4 activation verification therefore has not passed. This capture cannot distinguish silent staging/finalization failure, bootloader rejection, new-application failure, or stale identity/reporting. No RUN, settings, reset, clock, or additional OTA commands were sent. No repeat upload or guessed boot-header change follows from this result.

Tuya's [official serial protocol, Update MCU firmware](https://developer.tuya.com/en/docs/iot/tuya-cloud-universal-serial-port-access-protocol?id=K9hhi0xxtn9cb), checked on 2026-12-03, specifies an offset-only final packet, allows the MCU to omit its final acknowledgment, and then requires the MCU to answer a product-information query (`0x01`) with the new firmware version within one minute. The module transports the package without parsing its vendor-specific contents. This documents normal version confirmation, not ETaker-specific LED behavior or a required manual power-on. Our earlier five-minute wait was a precaution, not a documented installation duration. The actual MCU serial exchange was not captured, so this specification does not establish whether the device performed or passed that version check.

#### Offline handoff investigation after D4 verification did not pass

The stock serial handler sets bit 3 of `0x2000314c` on OTA start (`0x0801165e..0x0801166c`) and again on data/end packets (`0x08011670..0x0801167e`). The periodic reporting routine tests this bit at `0x08019254..0x0801925c`; when set it writes **RUN=0** to `0x200031c0` at `0x08019280`. This is an application control-state change, not merely suppression of a status report. Consequently, charging stopping during an upload is not evidence that the new firmware activated. The D4 post-upload snapshot includes DP127 `false`, consistent with this mechanism, but its cached provenance does not prove the current flag or identify the failure stage.

The offset-only final serial packet calls the real finalizer through `0x0801a4a8`. If either staged-body or metadata CRC fails, finalization returns without reset, but the callback still returns success. The serial handler then clears transfer state `0x200028be`, sends the normal `0x0b` acknowledgment at `0x08011796..0x0801179c`, and clears reporting-disable byte `0x2000692d`. **It does not clear the OTA bit in this path.** A subsequent invocation of the periodic reporting routine therefore forces RUN off again. Valid CRCs instead reach reset routine `0x08009068` before that acknowledgment/cleanup path.

Focused test `test_ota_final_packet_failure_acknowledges_and_keeps_run_inhibited` in [tools/test_mcu_firmware.py](../tools/test_mcu_firmware.py) executes the stock serial end-packet branch, callback, finalizer, and RUN gate against valid D4 staging, corrupted staged bytes, and corrupted committed metadata. It models the CRC peripheral and intercepts UART output/reset only; it does not model bootloader execution or prove that any physical flash write failed. The test passes: the valid case requests reset, while both invalid cases acknowledge, return without reset, clear the two transfer/reporting controls, retain the OTA bit, and force RUN from 1 to 0. A bit-clear control case leaves RUN at 1. No charger command or new firmware build was deployed for this check.

The OTA-sensitive timed branch at `0x0801f4fe..0x0801f59a` changes output-state byte `0x200069e7`; it is not itself a reboot timeout. The observed several-minute dark interval and automatic return remain unexplained. Do not equate this output pattern, a final acknowledgment, or lights returning with bootloader success.

The metadata handoff at `0x0801d598..0x0801d5fc` preserves the device's existing 192-byte metadata except for incoming staging descriptor bytes `0x30..0x57` and the recomputed metadata CRC. It does not install the package's first active-image descriptor wholesale. D4 changes only the package's header/body CRCs and the two body lengths; undocumented words `0x153`/`0x154` remain unchanged. The uploaded version advertisement and application string are separate from these boot fields. Their acceptance semantics, and the device's actual current metadata, are still unavailable; no guessed version-word edit is justified.

In the hash-pinned public wireless reference, completion callback `0x7476c` logs transfer result and clears the busy state; it contains no MCU version comparison. Separate routine `0x74a28` uses the stored MCU version via `0x75404`, builds attached-firmware attributes, and calls `tuya_iot_dev_update_attachs` (`0x9e810`, identified by its error-log literal). This does not establish that the version is freshly read at that point, nor that the actual charger runs byte-identical module code. Normal Tuya new-version confirmation remains distinct from our observed LAN FINISH.

Reference LAN completion check: in the public 3.1.28 module, the MCU data callback `0x747f0` itself sends the final offset-only serial `0x0b` packet, waits 3000 ms and publishes `gfw.evt.mcu.ota.end`. The LAN dispatcher `0xb4d84` sends FINISH `0x1c` with an empty payload only when the data handler returns `0xffffe6fe` after the file HMAC matches. An HMAC mismatch returns a `0x1b` error instead. The official app starts the same module-side update through the cloud confirmation API, with no separate activation command. `test_last_mcu_packet_and_lan_finish_result` in [tools/test_lan_ota_reference.py](../tools/test_lan_ota_reference.py) covers this. Our uploader is therefore not missing a final acknowledgment, and our FINISH means the module accepted the whole file and sent the MCU end packet. It does not show what the MCU or bootloader did next.

The proven new result is a silent rejection path that also inhibits RUN, not a diagnosis of the particular D4 attempt.

#### Version-only V154 upload result

private/F1000-Pro-MCU-1.5.4-version-only.bin (SHA-256 `f74c5ba08760cc3d18f673daca45f8e922826fe18a4a88ce810035825659201b`) differs from stock only in the version byte and the three CRC fields. It was uploaded once: all 109360 bytes plus FINISH. Unlike D2/D3/D4, the unit did not go dark. Instead all LEDs except Wi-Fi flashed, the power button was unresponsive and the Bluetti stopped charging. After the owner cut and restored power, the module reported stock 1.5.3.

Offline follow-up: the staging writer `0x0802164c` erases each 8 KiB page before programming, so leftover staging data is not the cause. The receiver emulation now includes V154 at the device's 256-byte chunk size and stages it exactly with a valid metadata CRC. The application-side checks therefore accept V154. The stock application only sets the OTA flag (`0x2000314c` bit 3) and never clears it, so the stuck state could only end with a reset. The flashing could not be tied to application LED code. Two explanations remain: silent on-device flash-write failure (the word writer ignores errors), or a reset into the unseen bootloader that rejected the image. The bootloader is not in the OTA package. Header words `0x153`/`0x154` resemble hex-encoded versions 1.5.3/1.5.4, but their bootloader meaning is unverified.

#### Official ETaker F2000 package comparison

The public [FlashDumps channel-9 archive](https://github.com/openshwprojects/FlashDumps/tree/main/IoT/zOTAz/Tuya/channel-9) holds an ETaker F2000 MCU 1.2.2 package. Its server path is in the same vendor folder as our F1000 package. Saved as private/etaker-F2000-MCU-1.2.2.bin, 64144 bytes, SHA-256 `742738fc60259e661384d0f91a757cd2c077cefd6145028d6f9a986156f0cadc`. Its header layout, CRCs, active address `0x08008000`, staging `0x08024000` and reset vector `0x080081b5` match the F1000 package. Word `0x14` is `0x22` and word `0x3c` is `0x23` for version 1.2.2, so these are not hex versions. In both official packages the staged word is the active word plus one, consistent with a monotonically increasing build counter. Hypothesis: the bootloader installs staging only if the counter exceeds the installed one. Every upload so far reused `0x154`. Built private/F1000-Pro-MCU-1.5.4-version-only-c155.bin (SHA-256 `4b01013f2411ef1dd896eaf4f5ffa3d29b7babe0fb5276dbb530e6a9a5081656`): V154 plus `0x14=0x154`, `0x3c=0x155`, with CRCs repaired. Not uploaded. The bootloader rule remains unverified.

#### V154C155 INSTALLED: counter rule confirmed

First attempt (log) dropped the LAN connection at 81920/109360 bytes. The unit stayed in OTA mode, blinking and not charging, until a power cycle restored stock with charging. The retry (log) sent all 109360 bytes plus FINISH. The LEDs went off, then returned with Wi-Fi only. Read-only verify: **DP132 = 1.5.4**, stock model string. **The device installed a modified MCU image.** Same body with counter `0x154` was rejected, while `0x155` was accepted. This strongly supports the bootloader's install rule being staged counter (`0x3c`) greater than the installed counter. The device now records `0x155`, so the next image must carry `0x3c >= 0x156` (and `0x14 = 0x3c - 1` to mirror official packages).

#### D4C156 installed; resume failure root cause and fix F1C157

D4C156 (D4 diagnostics, version 1.5.5, counter `0x156`) installed and reports valid snapshots. The module's LAN query returns cached DPs and closes connections quickly. `verify` now reconnects and sends refresh `0x12` for DP130 until a new controller tick arrives. Charging snapshot: selector `0x55`, ALT gate 3, ALT-side input 13.9 V. After van off (lights out) then on, the reproduced stuck snapshot showed no MCU reset (tick continuous), RUN/wake on and no faults. However the selector was **0**, ALT gate 1, and the ALT-side input 0 V.

Firmware trace: selector (`0x200044c4+0xb4`) holds four 2-bit offset self-check results (`|avg| < 3.0` gives 1). They are computed by `0x0801bf68` over 256 samples, which runs only while `+0xc4` bit0 (ALT converter "operating") is clear. The output-enable path at `0x08014660` requires the selector field. When the wake/run bit (`+0xc8` bit27) drops, `0x08014510` clears the selector and `+0xd4` bit0. On wake, `+0xd4` bit0 returns and `0x080145da` immediately sets `+0xc4` bit0. That blocks recalibration until 60000 idle loops, a fault or a reset, so output can never be enabled. A quick van off/on therefore locks the converter off until RUN toggle or power cycle.

Fix: replace the 62-byte block at `0x080145ce..0x0801460c` (same size; no external branch targets; r2/r3 dead on all following paths). It keeps the stock behaviour: set the operating mark when ALT input is present, and reset or increment the idle counter `0x20003020`. In addition it clears the operating mark whenever the selector's low field is 0, with or without ALT input. The stock self-check then reruns, so solar-only wake (which shares the selector via the PV startup gate `0x0801c3e8`) is covered too. Offset limits and all later safety checks are unchanged. `test_resume_fix_requires_offset_selftest_before_operating` executes stock vs fixed bytes for ALT and solar-only cases, including the counter. Image private/F1000-Pro-MCU-1.5.6-fix-F1C157.bin = D4 diagnostics + fix, version 1.5.6, counter `0x157`, SHA-256 `00260a085393c15e929833f8d74de33a54ab8836c0b0881844d58aa76bca9f71`. An earlier ALT-only variant (`127b7498...`) was never uploaded and is kept as `.superseded`.

**F1C157 installed and the van cycle is fixed (2026-12-03 ~20:20 PST).** Upload log: full transfer plus FINISH, dark, restart. Verify: DP132 = 1.5.6 with D4 snapshot. Owner test: van off until the charger went dark, then van on. The charger came back and the **Bluetti resumed charging without any button press or RUN toggle**; the identical test on D4C156 had stuck. Solar-only morning resume is still untested. The device counter is now `0x157`, so the next image needs `0x158`.

**Solar confirmed (2026-12-04):** the next morning, after sleeping overnight on F1C157, the charger resumed charging from solar on its own. Distinguishing actual staging failure from bootloader rejection or failed application startup still requires device-side staging/metadata evidence, bootloader code, or a fresh identifying MCU report. The currently verified software interfaces do not provide flash readback. No additional OTA, RUN toggle, reset, enclosure opening, or header mutation was performed.

### RUN recovery captured: command and resumed output verified

The owner supplied the 16:04:19 Android bug-report ZIP after the requested RUN recovery capture. Offline decoding produced private/run-toggle-capture-decoded.json, mode 0600, containing **521 AES/CRC-verified messages**. The transcript retains full decrypted payloads, including authentication material, for local research. No device or cloud commands were sent by the assistant.

The existing-binding login, query and report protocol remain the same as the earlier capture. All times below are **2026-11-03 PST**, derived from packet timestamps:

| Time | Capture evidence |
| --- | --- |
| 16:03:37.190 | Initial report, frame 279: RUN=true, PV=true, DC=true, `PV_CHG` / `DC_OUT`, solar 34.7 V / 0 W, DC 0 V / 0 W. |
| 16:03:41.304 | App frame 388, sequence 6: RUN=false. Channel reply at frame 392; device reports 127=false at frame 396, about 0.200 s after the write. |
| 16:03:44.880 | App frame 471, sequence 8: RUN=true, **3.577 s after the OFF write**. Channel reply at frame 475; device reports 127=true at frame 479, about 0.312 s after the write. |
| 16:03:45.753 | Solar power reports 3 W, about 0.873 s after ON. |
| 16:03:46.627 | DC voltage reports 36.0 V, about 1.747 s after ON. |
| 16:03:49.817 | DC power reports 1 W, about 4.936 s after ON; it subsequently reaches 18 W. |
| 16:05:57.571 | Last decoded report. Capture continues about 132.691 s after ON. |

The two setting-write payloads are exactly the four-byte prefix **`00 00 00 0c`**, followed by these respective UTF-8 JSON bodies:

```json
{"data":{"dps":{"127":false}}}
{"data":{"dps":{"127":true}}}
```

Both use outer command **0x801e**, response-to 0, session security flag 15, outbound marker 0x20. Each is followed by a device command-0x801f payload **`00 00 00 0c 00`** and a normal DP 127 Boolean report. This verifies these particular app writes and resulting state changes; the 3.577 s interval is an observed user action, not a documented required delay. The app also sends its existing time-related response and report acknowledgments; **no other setting writes were observed**. Separate incoming prefix-`00 00 00 04` messages contain `{"type":0,"stage":2,"status":2}`; their semantics are unknown and they are not evidence of charger sleep or a fault.

After ON, reported solar power spans **2-17 W** and DC power **1-18 W**. Reported solar voltage spans **19.2-35.3 V**, and DC voltage **8.3-36.2 V** despite the unchanged 36 V selection. These are asynchronous report ranges, not simultaneous input/output measurements or an efficiency calculation. Output resumption is verified; stable regulated 36 V operation, full panel output, energy actually accepted by the Bluetti, and overnight persistence are not. The source of the voltage fluctuations is not established by this capture.

**DP 133 never appears.** The old cloud fault 202 remains historical; this capture does not establish whether RUN cleared a protection latch or restarted another control state. It does not prove normal wireless-off deep sleep, nor justify disabling electrical protections or implementing unattended repeated retries.

Parser updates in tools/inspect_ble_capture.mjs add timestamps and retain unfamiliar channel requests/replies as unclassified hex. Complete-message framing, AES/CRC and every received report acknowledgment are still checked. The new capture ends with **nine report acknowledgments not observed**; the export explicitly records `validation.pendingReportAcknowledgments: 9` rather than claiming a complete exchange. All 521 message payload lengths and exact RUN request bytes/responses/confirmations were checked offline. The earlier 15-message capture still passes. No direct RUN-write mode or automatic recovery has been implemented; a future bounded manual equivalent must verify the state transitions and output, not merely successful transmission.

### Cached fault 202: documented SOLAR overcurrent

On 2026-11-03 the owner supplied a successful cloud shadow response for `sys_err_code`: DP 133, type `string`, value **"202"**, empty custom name. Its property timestamp is **1792425123545**, or **2026-10-19 15:52:03.545 UTC / 08:52:03.545 PDT**. The response timestamp is **1793750332999**, or **2026-11-03 23:58:52.999 UTC / 15:58:52.999 PST**. The cached property timestamp therefore predates the query by **15.338 days**. This is a historical cloud value, not a fresh BLE fault report or proof that the fault remains active. These timestamps were decoded with Node's Date/Intl APIs using America/Los_Angeles.

**The Pro manual, PDF page 26, troubleshooting row 5, explicitly labels code 202 as SOLAR Overcurrent.** The manual lists excessive load, excessive input current/power settings, and a faulty current-sampling circuit as possible causes. That row refers to the "CAR input port" despite the SOLAR label, so its detailed cause text may contain a copy/paste error; it does not establish the actual cause on this unit. The manual's listed actions include clicking the device button or turning off the app main switch, reducing input current/power settings, or repair. These are documented troubleshooting entries, not commands executed or a recommendation to change unrelated parameters.

The documented recovery action resembles the owner's successful workaround, making a protection-triggered stop worth investigating. It does **not** prove today's overnight failure is caused by 202, that it was active continuously since October 19, or that the electrical cause is known. Direct BLE reads still have not returned DP 133. Solar voltage with zero watts remains insufficient to distinguish low available power from an inhibited converter.

The owner subsequently confirms that Smart Life has **no fault/alarm details to inspect**, and reports **only a 200 W solar panel connected**. Do not ask for an unavailable fault screen. The panel rating makes a simple excessive-solar-power explanation less compelling, but does not establish current/voltage limits, exclude transients or sensing faults, or identify the setup at the historical fault timestamp. Panel model, Voc and Isc have not been supplied. The old 202 value is not a diagnosis of today's failure, and the lack of an app fault display is not proof of no fault.

**Recovery action now owner-confirmed:** toggling the app's main **RUN on/off restores unit function**. The Pro schema identifies RUN as read/write Boolean **DP 127 `sys_switch`**. This is more specific than a full power-button reboot or changing a port switch. It supports investigating a state that the RUN transition reinitializes or clears, but does not distinguish a firmware stall from a protection latch or input/output eligibility problem. The exact app write payload, transition timing, accompanying commands and successful post-toggle telemetry have not been captured; do not assume a single Boolean write fully reproduces the app action.

Next useful evidence is Bluetooth HCI capture of one supervised instance of the owner's usual RUN recovery while the failure is present and usable solar input is available, preserving the pairing and all other settings. Capture failed and recovered power readings and transfer a fresh Android bug-report ZIP using the already established workflow. Compare the app's actual write sequence and device reports before implementing a direct equivalent. Successful manual recovery does not justify repeated automatic retries. If 202 is freshly reported, investigate protection conditions before clearing it. Do not bypass overcurrent protection. No device changes or further cloud requests were made by the assistant to record this confirmation.

### Actual Pro model obtained and compared

On 2026-11-03 the owner supplied a successful response to `GET /v2.0/cloud/thing/<old-device-id>/model`. Its JSON-encoded `result.model` is preserved, decoded, in F1000-Pro-model.json, including the original Chinese labels and extension metadata. Request authentication headers were not saved or replayed. Model ID is **e1mxdh6w**, distinct from the F2000 reference model and from the previously verified Pro product ID `nejtlvjr9895c28s`; the model response itself does not repeat the product ID.

The single service exposes **35 properties, IDs 101-135: 21 read/write and 14 read-only**, with empty `actions` and `events` lists. An offline Node validation checked unique IDs/codes and all **38 values** in the existing BLE status capture against the Pro types, enum choices, numeric ranges and steps. Every captured value conformed. The initial status contained 34 properties; only **133** was absent. This validates interpretation of the captured data, not execution of writes or every allowed setting on the hardware.

Important differences from the F2000 reference, in decoded engineering units:

| DP / setting | Actual Pro schema | F2000 reference |
| --- | --- | --- |
| 103 / alternator charge power | 100-500 W, step 100 W | 100-1000 W, step 100 W |
| 104 / alternator charge current | 10-45 A, step 5 A | 10-70 A, step 10 A |
| 121 / DC battery charge current | 3-40 A, step 1 A | 3-60 A, step 1 A |

Schema ranges are not hardware ratings or recommended settings. In particular, measurement ranges and reverse-port modes do not authorize higher applied voltages or currents. Numeric decoding is raw / 10^scale; for example, captured DP 121=30 means 3 A, and DP 123=5 means 0.5 A. These battery-mode settings are not proof of active output current while DP 117 is `DC_OUT`.

Diagnostic implications:

- **133 `sys_err_code`** is confirmed for this Pro model: read-only string, maximum length 255, label meaning fault code. No value, error dictionary, encoding definition, history or clear-error command is supplied. The earlier unsuccessful targeted BLE read is not a zero-fault result.
- **134 `alternator_check`** is a read/write Boolean labeled alternator status detection; captured value was false. Its precise effect on input qualification, protection and restart behavior remains unverified. It is not identified as a sleep control and has not been toggled.
- **135 `car_chging_start_volt`** is a read/write charging start threshold: 12.5-28.0 V, step 0.1 V; captured 130 means 13.0 V. Captured alternator voltage was 12.5 V. The schema does not explain how DP 134 affects enforcement of this threshold or solar startup.
- **127 `sys_switch`** is the read/write RUN switch; captured true does not establish that the power-conversion stage is running. **129 `sys_fan_speed`** is read-only, not fan control.
- No explicit sleep timeout, automatic-restart setting, stop-threshold/hysteresis control, calibration parameter, debug command or error-history field appears in this exposed model. Firmware-private functionality is not ruled out. No additional IDs beyond the 35 in the F2000 reference were exposed.

Next read-only check: the existing Explorer **Query Properties** endpoint, `/v2.0/cloud/thing/{device_id}/shadow/properties`, can be queried with `codes=sys_err_code` for any cached fault report. Cloud shadow data must not be treated as live BLE state; inspect its timestamp, and an absent value is still not evidence of no fault. Do not repeat the same BLE 133 query expecting the schema lookup alone to change its result. No automatic recovery or setting writes have been implemented.

### Standard cloud specification returned no definitions

On 2026-11-03 the owner executed `GET /v1.0/iot-03/devices/<old-device-id>/specification` in the existing Western America project. The response was `success: true`, with `result` containing only `{"category":"MPPT"}`. Neither `functions` nor `status` definitions were returned. This was the standard-instruction-set endpoint selected from the saved API Explorer page, not the previously suggested `/v1.1/devices/{device_id}/specifications` endpoint.

This response does not establish the absence of custom datapoints, hidden controls, or faults; direct BLE already returned 34 datapoints. The saved Explorer sidebar also offers **IoT Core > Device Control > Query Things Data Model**, which is the next read-only schema request to try. Its response has not yet been obtained. Temporary request authentication headers were not saved or replayed.

### Additional raw information and targeted error read

On 2026-11-03 the owner requested advanced modes and more raw information. Added optional raw export to tools/inspect_ble_capture.mjs. private/capture-decoded.json contains all **15 AES/CRC-verified decrypted payloads**, packet/frame metadata, interpreted JSON reports, and the complete device-info payload. The export preserves credential-bearing protocol fields for local inspection, uses mode 0600, and refuses to overwrite an existing output. Verified all 15 payload lengths and file permissions. The 75-byte device-info extension starting at offset 46 is now visible; its individual fields are not yet reliably decoded and must not be presented as hidden charging controls.

Added `--read-dp CREDENTIALS-FILE ID` to the Swift reader, using the same read command and JSON `dpId` array observed in Smart Life. Offline tests verify the exact single-ID query, reject IDs outside 1..255, and distinguish target presence from unrelated updates. There is no datapoint-write command or automatic ID sweep.

**Live targeted read at 15:44:** existing-binding login and the query containing `dpId:[133]` were accepted. During the 12-second window only an unsolicited temperature value (128=20) arrived; **133 was not returned**. Log: private/error-query-20261103-154424.log. This neither proves a zero error code nor establishes whether the field is unsupported, conditionally reported, or handled differently by the targeted-query implementation. No settings changed. The subsequent reporting-only update was tested offline; no additional live query was made.

Available documented mode families include fixed-voltage DC output, battery charging/pre-charge, power-station charging, and reverse alternator-port charging/activation. These are not newly discovered factory modes. No hidden sleep timeout, automatic-restart setting, calibration register, MCU debug console, persistent error-log interface, or arbitrary firmware/memory access has been verified. The next useful source for additional exposed controls is the actual Pro product schema (parameter definitions, access and allowed values); the F2000 schema is not a safe substitute. Direct raw status and protocol capture access are verified independently of such a schema.

### Capture-matched direct status access (latest, verified)

The supplied bug-report ZIP contains a 35,656-byte `FS/data/misc/bluetooth/logs/btsnoop_hci.log`. The earlier two dumpstate text files were generation logs. tools/inspect_ble_capture.mjs uses the already-installed Wireshark decoder, reassembles Tuya messages, and checks AES decryption and CRC. All **15 captured messages** passed; reconstructed login and all three report acknowledgments match Smart Life byte-for-byte. A temporary private capture file is removed after decoding.

The working app differs from the earlier upstream-derived probe:

- Its outbound marker remains `20`, although device responses use `40`. Session requests use ATT Write Command.
- Its accepted code-1 login payload is **86 bytes**: UUID(16) + first six local-key bytes + device ID(22) + `00 01` + full local key(16) + sec key(16) + `00 00 00 00 01 01 00 00`. The final bytes reproduce this device's captured capabilities; their individual meanings are not established. Flag 15 and the existing session-key derivation are correct. Login response `02` means the existing binding was accepted.
- The status query is code `801e`, payload `00 00 00 0e` + JSON `{"data":{"dpId":[]}}`. Acceptance is code `801f`, payload `00 00 00 0e 00`. Complete JSON reports contain prefix `00 03 00`, a varint body length, marker `40`, inner code `00 0d`, then JSON. An acknowledgment contains `00 03 00` and three copies of that length as big-endian 32-bit integers, with outer `response_to` zero.

The updated tools/ble_probe.swift uses this observed protocol, requires the captured bound 121-byte device-info profile (4.8, flags `25`), sends one login and one query, acknowledges reports, and collects for 12 seconds. It refuses unsupported inner fragmentation rather than guessing. It sends no charging-setting, reset, unbind, OTA or time-update commands. Offline tests passed for the guarded extended login, query, JSON reports, acknowledgments, malformed inputs and omitted time replies; editor diagnostics were clean.

**Live verification, 2026-11-03 15:37:** phone Bluetooth off, Mac connected at -36 dBm, login and query accepted, **34 initial datapoints and four live updates** received, clean disconnect with exit 0. Code-8014 requests were ignored and status still worked. Log: private/status-20261103-153724.log. This is verified direct BLE access using saved keys, with no cloud calls during the probe.

The actual device reports model `F1000pro v2` (130), hardware `2.1.0` (131), software `1.5.3` (132). These version datapoints supersede the legacy device-info decoder's unhelpful `0.0` fields. Run (127), solar (107), DC (116), alternator (101) are true; ETaker output (113) is false. Modes are `ALT_CHG` (102), `PV_CHG` (108), and `DC_OUT` (117). DC set voltage (118) is `36V`, current-limit value (119) is 14, measured voltage/power (125/126) are both zero. Solar voltage (111) initially reports raw 360, later 347/348/347, with power (112) zero. Alternator voltage/power/start threshold (105/106/135) are 125/0/130. Temperature (128) changes from 16 to 19; fan (129) is zero. Datapoint **133 is absent**, not confirmed zero. Remaining raw values are in the saved log. This is an observed Pro status map, not a complete writable schema or verified hidden-settings list.

### Error logs, sleep and zero output: current evidence

- No readable charger error-history/debug-log interface has been identified. The F2000 reference names read-only string DP 133 `sys_err_code`, but neither the captured app query nor our live Pro query returned it. A targeted search of the phone report for charger identity/error/status metadata found only launcher shortcut labels, not an internal charger fault log. This does not prove no logs exist in the charger.
- The device is not in the manual's documented wireless-off deep sleep: it accepts authenticated Bluetooth sessions and sends changing telemetry. A standby state, inhibited converter or missed restart inside the power controller remains possible; no explicit sleep-state field was returned.
- Panel voltage around 35-36 V does not establish usable input power. Both solar and output watts are zero; the voltage may be near open circuit because no current is being drawn, or the source may lack usable power. Run/port enable values do not prove the converter has started. The usual ETaker-output priority condition is not present because that output is disabled.
- The owner's overnight/restart pattern makes a control-state or restart problem plausible, but does not diagnose it. The next discriminating evidence is a failed-versus-working status comparison under comparable sunlight, using the owner's known successful wake action. No reset/control experiment, persistent fix or fault clearing has been performed.

### Earlier direct status attempt (failed)

The owner's post-query screenshot at phone time 3:06 shows Run, alternator, solar and DC enabled; proprietary ETaker output disabled. Solar is 36.5 V / 0 W; DC is 0.0 V / 0 W; alternator is 12.5 V / 0 W with a 13.0 V starting threshold. Temperature is 14 C and fan is 0%. The separate `36V` output label is still not independently identified. The device-info query did not restore charging as shown by this screenshot. No physical indicator state can be established from this app image.

Added `--read-status private/device-mobile.json` to tools/ble_probe.swift. It requires the mobile key pair, first obtains device info and refuses an unbound or non-v4 device. Following upstream `_build_pairing_request`, it sends code 1 with UUID + first six local-key ASCII bytes + device ID (44 bytes). The session key uses MD5 of local key + sec key + the six device-random bytes. Session frames use flag 15 and protocol marker `40`. Only an accepted login response allows the empty code-3 status query. Collection is bounded to 12 seconds after login, with no automatic retries. The implementation can parse typed v4 reports and acknowledge them; it does not send settings, unbind, reset, OTA or clock updates. This existing-device session operation is named PAIR in the upstream protocol; it is distinct from the earlier code-0-only probe.

Offline compilation/tests passed: both device-info modes, binding/protocol guards, exact login/query/ack sequence, raw typed/timestamped reports, malformed payload rejection, denied-login behavior and omitted clock replies. An independent Node AES/CRC fixture matched the dummy-key login packet. Editor diagnostics were clean. These tests do not establish on-device compatibility.

**Actual result, 2026-11-03 15:14:** after the owner confirmed phone Bluetooth was off, the probe connected at -45 dBm, completed another CRC-valid flag-14 device-info exchange, and sent code 1 once. The peripheral then disconnected with CoreBluetooth error 7 before a login response was received. **No code-3 query, datapoint values or report acknowledgments occurred.** Log: private/status-20261103-151432.log. The failure does not establish whether the key derivation, transport, protocol variant or another device condition caused the disconnect. A follow-up source check confirmed upstream's six-byte login-key selection; no further live attempt was made.

The owner subsequently confirmed **Smart Life still connects** after restoring phone Bluetooth. App connectivity remains functional; this does not establish charging recovery or explain the probe's login failure.

Next: capture the working app's Bluetooth HCI handshake to discriminate session/framing differences before another probe variant. [Android's Bluetooth debugging documentation](https://source.android.com/docs/core/connect/bluetooth/verifying_debugging) specifies enabling Bluetooth HCI snoop in Developer options and restarting Bluetooth. The default in-memory snoop excludes personal data, so it is not a substitute for explicitly enabled full logging.

Capture procedure for the phone: enable Developer options if necessary; select Enabled/full (not Filtered) for Bluetooth HCI snoop logging; toggle phone Bluetooth off and on; open the charger in Smart Life and allow live readings to update for about 15 seconds without changing controls. Generate a full Android bug report and transfer its ZIP to the ignored `private/` directory, then disable HCI logging. Inspect the archive for a full Bluetooth snoop before assuming it contains the required ATT payloads. Android also documents `btsnooz.py` extraction from bug-report text, but inclusion and payload completeness on this GrapheneOS build remain unverified. No root or USB-debugging setup has been requested yet.

The capture has not yet been made. No actual Pro DP schema, internal fault state or persistent fix has been established.

### Matched mobile credentials and successful device-info exchange

On 2026-11-03, the owner confirmed an email/password Smart Life account and country calling code `1`. Installed [tuya-mobile 1.2.0](https://github.com/abovecolin/tuya-mobile) in the workspace-local Python 3.14 virtual environment, pinned in requirements.txt. No Home Assistant installation is required.

tools/get_mobile_credentials.py explicitly selects Smart Life, limits password submissions to one, retrieves credentials only for the target device ID, and requires matching device ID, UUID and product ID. The owner entered the password directly into a hidden terminal prompt. Login and identity checks **succeeded**. The matching `local_key` and `sec_key` were saved together in private/device-mobile.json, a new mode-0600 file; private/device.json remains the original baseline. Password/session tokens are not saved. Existing output files and symlinks are refused. Four offline tests in tools/test_mobile_credentials.py passed, covering identity/key validation, protected storage, targeted single login and sanitized authentication failure.

The Swift probe now selects security flag 14 and `MD5(local_key + sec_key)` when the supplied file contains a valid sec key; it retains legacy flag 4 for the original baseline. Independent Node request fixtures and synthetic response/CRC/security rejection checks passed for both modes. No automatic fallback or retry was added.

**Actual paired-key BLE result:** connected to `<ble-peripheral-uuid>` at -44 dBm, subscribed to FD50 notifications and sent exactly one code-0 request with flag 14. Received a successfully decrypted, CRC-valid response matching the request sequence and command, with a 121-byte payload. The parser displayed protocol `4.8` and bound `true`. Its legacy-offset firmware/hardware fields displayed `0.0`; do not treat these as established firmware versions without checking the protocol-4.8 payload layout. The valid response ties the observed BLE peripheral to the retrieved charger key pair and establishes a working device-info exchange. The probe disconnected cleanly.

This was **not** a completed session-login/pair command, a Pro datapoint read, or a charger-control operation. No charging settings, resets or OTA commands were sent. The overnight inactivity fault and persistent recovery remain unresolved. Next: verify the protocol-4.8 session/DP path and obtain the actual Pro schema before any settings writes; the F2000 reference remains unverified for this device. A working local device-info request now demonstrates that this part of communication does not require the charger to be cloud-online.

Reproduction (keep phone Bluetooth off during the BLE probe):

```sh
.venv/bin/python -m unittest discover -s tools -p test_mobile_credentials.py -v
/tmp/etaker-ble-probe --self-test
/tmp/etaker-ble-probe --device-info private/device-mobile.json
```

The Mac is disconnected. Re-enable phone Bluetooth for Smart Life. Whether the successful query itself changed the original pulsing/charging condition has not yet been reported.

### Initial cloud credentials and legacy device-info test

The owner successfully linked the Smart Life account to the ETaker Diagnostics project in Western America and supplied a successful response from `GET /v2.0/cloud/thing/batch?device_ids=<old-device-id>`. It identifies model `F1000Pro`, category `MPPT`, product ID `nejtlvjr9895c28s`, internal Tuya UUID `<device-uuid>`, and a 16-character local key. `is_online` is false. The product ID differs from the unverified F2000 reference. No actual Pro DP schema was included.

Device-specific credentials are now stored in private/device.json, under the existing ignored `private/` directory. Directory/file permissions were set and checked as 0700/0600, and the JSON identity and key length validated without printing the key. The pasted cloud token/signature were not saved or replayed. The internal Tuya UUID is distinct from the host-local CoreBluetooth UUID.

The phone's Bluetooth was disabled again by the owner. A new `--read-info` mode connected to the same FD50 peripheral, read characteristic `00000003-0000-1001-8001-00805F9B07D0` exactly once, and received **zero bytes** before disconnecting cleanly. Advertised FD50 service data was `4b0c001016ffcf41323a75cd2d9ed82ebe43ccc4`; this has not been decoded or used to prove the peripheral's cloud identity.

Newer [ha-tuya-ble](https://github.com/ha-tuya-ble/ha_tuya_ble) and [ShonP40/Tuya-BLE](https://github.com/ShonP40/Tuya-BLE) implementations support the FD50 characteristic family, unlike the older PlusPlus-ua version. Source inspection found a device-info request with command 0, payload `00f3`, initial protocol marker `20`, legacy security flag 4 and AES-CBC login key derived from MD5 of the first six ASCII local-key bytes. Compatibility is product-dependent; matching GATT UUIDs is not sufficient.

The probe's new `--device-info private/device.json` mode was tested offline against an independent Node AES/CRC fixture with a dummy key, a synthetic response, and malformed/security-flag/CRC rejection cases. Compilation and offline tests passed. It is pinned to this device's identifiers and makes **one** device-info request, with no automatic variant retries. It includes no pairing, reset, OTA or charging-control command.

**On-device result:** connection succeeded at -39 dBm; notification subscription was enabled and one legacy-key device-info request was written to the command characteristic. No answer arrived within 12 seconds, and the probe disconnected cleanly. This was an application-protocol request plus a notification subscription, not a no-write scan. Authentication, firmware retrieval, Pro datapoint reads and charging recovery remain **unverified**. The timeout does not distinguish key derivation, request framing, target identity or other firmware behavior. Do not interpret it as a bad local key or repeatedly send alternatives blindly.

Current upstream [security.py](https://github.com/ha-tuya-ble/ha_tuya_ble/blob/main/custom_components/tuya_ble/tuya_ble/security.py) supports both legacy key derivation and a `local_key` + `sec_key` variant. The owner's response has no `sec_key`. Upstream [cloud.py](https://github.com/ha-tuya-ble/ha_tuya_ble/blob/main/custom_components/tuya_ble/cloud.py), `get_mobile_device_credentials`, retrieves a matching localKey/secKey pair through a separate mobile account login and checks device/product identity. That login has not been performed. [Issue #349](https://github.com/ha-tuya-ble/ha_tuya_ble/issues/349) also reports FD50 devices with security flags 11/12 not covered by the common derivations, so obtaining sec_key would not itself prove compatibility. Capturing the working Smart Life Bluetooth handshake is another possible discriminating check.

No charger settings, firmware or persistent pairing were changed by the probe. The phone's Bluetooth was last OFF and the Mac is disconnected; re-enable phone Bluetooth to restore Smart Life access. The owner has not yet reported whether the original pulsing condition changed during these probes.

### Earlier discovery baseline

Native CoreBluetooth discovery and a targeted GATT connection succeeded on macOS on 2026-11-03. No dependencies were installed. The first 20-second scan, while the phone was connected, found no clearly identifiable ETaker advertisement. After the owner temporarily disabled Bluetooth on the phone, a strong `TUYA_` advertisement appeared at -40 dBm, with service `FD50`. This makes it a strong charger candidate, but its generic name is not definitive model identification.

- macOS peripheral UUID: `<ble-peripheral-uuid>`. This is a host-local CoreBluetooth identifier, not a Tuya device ID or BLE MAC address.
- Advertisement manufacturer data: `d007000004a895b44bbf646431bb67f42540c31b738d`. Recorded without inferring a product ID or key from it.
- Targeted connection succeeded at -51 dBm. GATT discovery returned service `FD50` and three characteristics:
	- `00000001-0000-1001-8001-00805F9B07D0`: write and write-without-response.
	- `00000002-0000-1001-8001-00805F9B07D0`: notify.
	- `00000003-0000-1001-8001-00805F9B07D0`: read.
- The probe then disconnected cleanly. No characteristic values were read, no notifications subscribed to, and no application protocol/authentication, pairing, reset or charging-control commands were sent. GATT discovery establishes connectivity, not authenticated charger access or recovery.
- [Existing Tuya BLE integration](https://github.com/PlusPlus-ua/ha_tuya_ble) documents local operation using device ID and encryption key obtained from Tuya cloud. Its listed supported devices do not establish ETaker compatibility. It is a protocol/authentication lead, not a ready-made charger integration. No cloud login or key retrieval has been performed.

**Protocol mismatch discovered on source inspection:** that integration's [constants](https://github.com/PlusPlus-ua/ha_tuya_ble/blob/main/custom_components/tuya_ble/tuya_ble/const.py) use service `A201`, notification `2B10` and write `2B11` in the Bluetooth base UUID namespace. These do **not** match this peripheral's FD50/custom characteristics. Its [credential model](https://github.com/PlusPlus-ua/ha_tuya_ble/blob/main/custom_components/tuya_ble/tuya_ble/manager.py) requires internal `uuid`, `local_key`, `device_id`, `category` and `product_id`. Do not use this library unchanged or assume replacing UUID constants makes its framing/authentication compatible. Both FD50 protocol identification and authentication remain unresolved; a local key alone is not yet a proven solution.

The documented account-metadata route is a Tuya developer cloud project linked to the existing Smart Life account (see S5): create/select the project in the account's correct data center, link via Smart Life's QR scanner, and locate the exact Virtual ID above. This links the account without resetting/re-pairing the charger, but grants project access to linked devices and depends on API permissions/trial availability. It has not been performed. TinyTuya is a possible cloud metadata/key retrieval tool here, **not** an FD50 Bluetooth client. Confirm a full Smart Life account rather than guest mode before attempting linkage.

Probe source: tools/ble_probe.swift; macOS permission metadata: tools/ble-probe-info.plist. Build and run from the workspace root:

```sh
plutil -lint tools/ble-probe-info.plist
swiftc tools/ble_probe.swift -o /tmp/etaker-ble-probe -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist -Xlinker tools/ble-probe-info.plist
/tmp/etaker-ble-probe
/tmp/etaker-ble-probe --inspect <ble-peripheral-uuid>
```

Default mode only scans advertisements for 20 seconds. Inspection requires an explicit UUID plus an observed connectable FD50 advertisement, enumerates services/characteristic permissions, then disconnects. Both modes have a 45-second overall deadline. The source and permission metadata compiled successfully; both scan mode and inspection mode ran successfully on this Mac. The phone's Bluetooth was last left OFF for the test; it may be re-enabled to restore app access after the probe disconnects. Preserve the pairing.

### Evidence and working hypothesis

- The Pro manual's LED table (PDF p.5) defines **STA breathing** as "Started but not meeting operating conditions"; solid STA means running. Confirm which LED pulses before applying this interpretation.
- The same table defines the ON/OFF indicator being off as sleep. Section 5.4.1 (PDF p.24) describes long-press shutdown as low-power sleep with the wireless module off and no Wi-Fi wake capability.
- App recovery therefore suggests an app-reachable standby/charging-control state rather than that documented wireless-off sleep. The exact app action, live connectivity and indicator states remain unverified; this is a hypothesis, not a diagnosed firmware defect.
- [F2000 owner report #25, March 17, 2025](https://diysolarforum.com/threads/etaker-f2000-alternator-and-solar-charger.97123/post-1384649) describes sometimes needing app/unit resets for solar or alternator recognition. It does not specifically establish overnight sleep, pulsing LEDs, a fix, or F1000 Pro behavior.
- No dedicated sleep timeout, auto-wake or automatic-restart control appears in the published 35-DP F2000 reference. This does not rule out additional Pro-specific or internal firmware controls.

### Cheapest discriminating observation

During the next naturally occurring failure, with usable daylight or the engine running, capture the app screen **before changing anything**, then again after the usual successful recovery action:

1. Main run switch and individual input/output switches; note whether opening the app alone starts charging or a command is required.
2. Solar and alternator voltage/power, output voltage/power, temperature, and any error/alarm message. Note whether readings are updating rather than cached. Solar voltage alone does not establish available charging power.
3. Which LED breathes, whether ON/OFF stays lit, and whether ERR is lit or flashing.
4. Exact recovery action: main run ON, main OFF then ON, a port switch, or physical long-press restart. Record the connected battery/power-station model, output mode and firmware version too.

An OFF main switch would point toward a lost run command or control-state transition; it would not by itself establish why that happened. An ON main switch with enabled ports, fresh telemetry and recovery after an OFF/ON cycle would instead support investigating a stalled restart/eligibility state. A reported fault, full receiving battery, sleeping power-station input or unavailable source power must be distinguished before automating recovery.

For subsequent Tuya comparison, the F2000 reference candidates are `sys_switch` (127), input switches (101/107), output switches (113/116), port voltages/powers and `sys_err_code` (133). These IDs are not verified for the Pro and are **not write instructions**.

### Possible workaround, not yet validated

Because manual app recovery reportedly works, reproducing that exact command through a supported Smart Life scene or a verified local interface may avoid a morning button press. First establish which command works and whether it is exposed to automation. App control does not guarantee scene support, LAN support or unattended network availability; a sunrise schedule alone also does not prove sufficient solar power.

Do not implement repeated OFF/ON retries or automatic fault clearing based solely on zero charging watts. Any eventual workaround must preserve intentional shutdowns, respect faults and battery protections, have bounded attempts and an easy disable, and be tested under supervision. Do not lower alternator thresholds, disable alternator detection or alter port direction as a speculative sleep fix. No automation, device write, firmware update or network scan has been performed.

## App and pairing

The original PDF is more specific than the shortened Manuals+ page [S2]:

1. Power on by holding the button for 3 seconds.
2. Double-click; the STA light starts flashing.
3. Hold the button another 3 seconds; the manual describes a rapidly flashing wireless indicator becoming slower to indicate pairing mode.
4. In Smart Life, sign in, enable Bluetooth, and use Add Device / + (pp.12-13).

These are reference instructions, **not a recommendation to reset an already-working pairing**. Preserve existing settings/account access first. Tuya local keys can change when devices are reset or re-paired [S5]. Bluetooth-assisted onboarding does not prove a publicly accessible BLE control protocol. The manual also discusses Wi-Fi setup, but live network behavior has not been tested.

Smart Life Android package: `com.tuya.smartlife`, linked by TinyTuya's setup documentation [S5]. Use official app stores, not an arbitrary ETaker APK from a mirror.

## Recommended investigation

### 1. Preserve the current state

- Record exact model and hardware revision from the label; redact serial numbers before publishing photos.
- Record app name/version, charger firmware/module versions, and all current settings/screens.
- Identify the desired missing setting: for example alternator cutoff/restart hysteresis, voltage precision, current limit, input priority, or charge stages. These are investigation targets, not confirmed capabilities.
- Keep the working pairing. Do not update firmware, reset, change port direction, or run activation/reverse-charge tests merely to collect information.

### 2. Read Tuya metadata and schema

If the charger is already in Smart Life, link that account to the correct-region Tuya developer project using the documented TinyTuya setup process [S5]. This does not require ETaker to answer support requests, but still depends on Tuya's account/cloud services and permissions.

Retrieve the device's product ID, firmware information, current status, supported functions and data-point definitions. TinyTuya documents cloud methods `getstatus`, `getfunctions`, `getproperties`, and `getdps`. Record for each parameter:

- Numeric DP ID and function code/name.
- Type: boolean, integer, enum, bitmap, string or raw.
- Read/write capability.
- Units, scale, minimum, maximum, step, and allowed enum values.
- Corresponding app label and observed value.

Compare schema against the app. A writable DP omitted from the screen is evidence of an additional exposed control; an unfamiliar DP is not automatically a safe setting. A raw field may encode multiple parameters and requires decoding before any writes. Cloud functions can be incomplete or standardized; don't assume they are the complete MCU register map.

Compare the result with the F2000 reference rather than assuming a match. Its schema has separate alternator power/current limits, an alternator-detection flag, and a starting-voltage parameter. Its battery-voltage step is 0.5 V in the schema itself, so finer precision is not established by bypassing an app slider. No separate stop-voltage/hysteresis, fan-control, absorption/float or calibration parameter appears in those 35 entries.

If the cloud returns incomplete mappings, TinyTuya documents a developer-project "DP Instruction" mode [S9]. That is a cloud configuration change, not a read-only query or firmware unlock; consider it only after inspecting the initial results and preserve existing configuration/dumps. It has not been enabled here.

Tuya developer services have quotas/trials and changing account requirements. Do not assume unlimited free cloud access. The TinyTuya wizard can enumerate other devices linked to the account too; limit what is collected/shared.

### 3. Test local reads, conditionally

Hypothesis: this Pro uses Tuya Wi-Fi networking with a local status interface. The first discriminating check is device discovery on the same LAN, followed by one authenticated status read using the **actual** device ID, local key, IP and protocol version [S5]. No charger-setting writes are needed.

TinyTuya documents discovery via UDP 6666/6667/7000 and device communication on TCP 6668. Do not expose these ports to the Internet. Discovery failure alone does not disprove Tuya: isolation, power-off, onboarding state, and transport differences must be distinguished.

Use the generic `Device` abstraction and a status read, not copied smart-plug examples with switch writes. **Never assume DP 1 is the charger run switch.** No LAN scan, dependency installation, cloud login, or status query has been performed here.

Successful local reads would establish an independent monitoring path. Safe local writes would still require confirmed mappings and controlled verification. Cloud-independent operation must be tested separately; obtaining a local key does not itself prove indefinite offline operation.

### 4. Only then investigate deeper interfaces

If the desired control is absent from the exposed schema, inspect the device-specific app panel/schema and any legitimately available firmware metadata before considering hardware access.

Possible later paths are BLE service enumeration, or identifying a separate Tuya radio module and MCU serial interface from board photographs. These are **hypotheses only**: no chipset, UART pinout, logic voltage, bootloader, firmware image or compatible replacement firmware has been identified. Do not assume ESP32/ESP8266, Modbus, Tasmota, ESPHome or OpenBeken compatibility.

A replacement network-module firmware would not necessarily change the power-control MCU's limits or charging algorithm. Do not flash F2000 firmware onto a Pro, or assume a visually similar rebrand is firmware-compatible.

## Community findings and leads

- DIY Solar Forum's F2000 thread also discusses the F1000 Pro [S3, S4]. It is useful for leads but is not a Pro protocol specification.
- Post #26 (2025-04-04) identifies the Pro as a smaller, lower-power sibling with similar modes. This is an owner comparison, not proof of identical firmware.
- Posts #24 and #27 report unanswered support; posts #67-68 in June 2026 question continued business activity. These are consistent with the owner's reported support experience.
- Post #68 (2026-06-17) reports an **F2000** firmware update the previous day, with B5000 integration in the release notes. This does not establish an available Pro update or responsive support today.
- Post #66 links an ACOPOWER dual-input charger as a possible clone. Hardware/firmware equivalence remains unverified.
- Post #69 links the Chinese ETaker G1/G3 product ecosystem. This may provide another documentation lead, not a verified Pro service tool.
- Post #39 reports two F2000 failures associated by the owner with solar-port use. Cause is unverified and the model differs; it reinforces avoiding experimental port-role changes on an installed battery system.
- Tuya Local PR #4655 [S8] supplies actual F2000 DP definitions and a proposed profile covering the native app controls. The author states that the main System Power must be off to edit settings. The maintainer requested naming/entity-structure changes; the PR later closed with the reason "Unresponsive contributor." The posted validation is contributor-reported software validation, not a Pro hardware test.

The ACOPOWER page redirected through Shopify authentication, and the linked Chinese product page did not yield readable content. Those leads remain unverified. Basic GitHub repository search found no relevant standalone ETaker project; PR search found the useful integration above. The current Tuya Local directory listing was truncated, so it was not treated as an exhaustive search of all supported devices.

No verified F1000 Pro service password, hidden engineering menu, DP map, custom firmware or teardown was found in the sources reviewed so far. This is a bounded search result, not a claim that none exists.

## Safety and data handling

This is a high-current battery charger. Unknown settings can change port direction, voltage or current, discharge the starter battery, or damage a connected battery/power station. Do not fuzz DP writes, exceed label ratings, bypass thermal/current protection, or test guessed values. Battery chemistry, BMS, wiring, fusing and connected-device limits all matter.

Research should start with metadata and reads. Any later write test needs an identified parameter, supported range/scale, known baseline/rollback, stopped charging, and an appropriately protected setup. Treat hardware probing as a separate task requiring electrical isolation and confirmed safe measurement methods.

Local keys, cloud API secrets, device IDs, account dumps, serial numbers and Wi-Fi details should not be committed or pasted into chat. Share only redacted schema/status data. Retain private originals securely.

## Sources

- **S1, primary document via third-party host:** [F1000 Pro manual PDF](https://wayfarervans.com/wp-content/uploads/2025/07/ETaker_F1000_PRO_Alternator_Charger-01-06_compressed.pdf). Downloaded and parsed locally; 27 pages. Local copy linked above.
- **S2, secondary conversion:** [Manuals+ Pro manual page](https://manuals.plus/m/09fac9cc5504ac6b0706edd21fa2346b4b1f41e41dfeb28194627bc7fc6530d1). Useful discovery link, but its shortened pairing instructions omit a step present in the PDF.
- **S3, owner reports:** [DIY Solar Forum, page 2](https://diysolarforum.com/threads/etaker-f2000-alternator-and-solar-charger.97123/page-2).
- **S4, owner reports and further leads:** [DIY Solar Forum, page 4](https://diysolarforum.com/threads/etaker-f2000-alternator-and-solar-charger.97123/page-4).
- **S5, tool documentation, not device-specific compatibility proof:** [TinyTuya](https://github.com/jasonacox/tinytuya). Documents Smart Life activation, discovery, local keys, status/function/schema APIs and local protocols 3.1-3.5.
- **S6, manufacturer index:** [ETaker manuals](https://www.etakerpower.com/pages/user-manuals). Retrieved index links the older F1000 and F2000 manuals; avoid mixing them with the Pro.
- **S7, manufacturer marketing:** [F1000 Pro product page](https://www.etakerpower.com/products/f1000-pro-smart-charger-for-power-stations-batteries-1000w-dual-input-car-solar-charging-adjustable-12-48v-dc-output-app-enabled-for-truck-rv-marine-use). Retrieved page showed $219 versus $379 regular price and sold out. Marketing is not an electrical engineering specification.
- **S8, unmerged community integration and schema:** [Tuya Local PR #4655](https://github.com/make-all/tuya-local/pull/4655), contributor jessestowe; [profile diff](https://github.com/make-all/tuya-local/pull/4655/files). Product ID `ex0nj9l2thnxwmby`; schema model ID `e1kmky48`. Neither is confirmed for the Pro.
- **S9, optional cloud mapping configuration:** [TinyTuya DP mapping documentation](https://github.com/jasonacox/tinytuya/blob/master/DP_Mapping.md).

Search limitations: Google returned a JavaScript challenge; some DuckDuckGo queries later hit a CAPTCHA; ManualsLib returned 403. Search-engine AI summaries were not used as evidence. No account login or private-group content was accessed.