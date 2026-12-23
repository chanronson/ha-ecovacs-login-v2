# T90 Omni Pro support — design

## Intent and why

The user owns a DEEBOT T90 PRO OMNI Care robot. Home Assistant shows no
entity for it. The user needs an installable custom-component package that
makes the robot appear and work.

## Facts found (verified 2026-12-15)

- User Home Assistant: Core 2026.12.2, Python 3.14.10, OS 18.4 (HA MCP
  `system_health__get_system_info`).
- The Ecovacs config entry state is `loaded`.
- HA search for `ecovacs`, `T90`, `deebot` returns no entity or device.
- HA system log (logger `custom_components.ecovacs.controller`, 2026-12-11)
  shows: `Device "DEEBOT T90 PRO OMNI Care" not supported` with
  `class: 'nv8fz5'`, `company: 'eco-ng'`,
  `model: 'SHAKESPEARE_PRO_BLK_INT_COSTCO'`.
- Cause: `controller.py` only logs `devices.not_supported` and creates no
  entity. `deebot-client==18.7.0` (current pin) has no `nv8fz5` hardware
  profile, so `ApiClient.get_devices()` puts the device in `not_supported`.
- `deebot-client 18.9.0` (2026-12-11, PR #2041) adds `nv8fz5`. In 18.9.0 the
  `nv8fz5.py`, `twunby.py`, `k2iwaq.py`, `7fpaed.py`, `cgkjbx.py` and
  `wtucka.py` profiles are identical (verified by diff of the wheels).
- That shared profile still uses the legacy `clean`/`CleanArea` commands.
  T90 firmware rejects them (`rcp not support`, HA issue #193660).
  Upstream PR #1860 (open, unmerged) fixes this with `CleanV2` variants:
  `CleanV2StopAndReturn` (stop → `stop_and_return`) and `CleanRoomsV2`
  (rooms as `freeClean` `"cleanings,room"` pairs joined by `;`).
- `auth_patch.py` uses private `deebot_client.authentication` names
  (`_CLIENT_KEY`, `_CLIENT_SECRET`, `_PRIVATE_API_PATH_FORMAT`,
  `__sign`, `__encrypt_account`, `__complete_login`, `__do_auth_response`,
  `__expect_dict`, `__request_metadata`). All names and signatures still
  exist unchanged in 18.9.0 (verified by grep/diff of both wheels).
  Internal bodies changed (ECC public keys PR #1937, `meteorjson`,
  token-validity default) but the contract `auth_patch` uses does not.
- Every `deebot_client` import in the local component resolves in 18.9.0
  (verified by AST import check: 0 missing).
- `const.py` already covers all `twunby`-family lifespans and the three
  station actions (`EMPTY_DUSTBIN`, `DRY_MOP`, `WASH_MOP`).

## Goals

1. Pin `deebot-client==18.9.0` so class `nv8fz5` resolves to a vacuum.
2. Keep login v2 working on 18.9.0 (existing test suite must pass).
3. Apply the PR #1860 `clean_V2` behaviour for the `twunby` family inside
   the custom component, without forking or vendoring the whole library.
4. Expose blocked devices in diagnostics so the next unknown class is
   visible without log digging.
5. Ship an install ZIP + SHA-256 and updated README.

## Non-goals

- No upstream PR submission (user can submit later).
- No new HA platforms or entities beyond what the profile provides.
- No support claim for unknown classes (e.g. `qqp88t`); they stay logged.

## Approaches considered

1. **Forked wheel** (e.g. `salvatore-081/ha-ecovacs-t90`): trusts a
   third-party prebuilt wheel and pins an old base. Rejected.
2. **Stay on 18.7.0 + patch**: does not help `nv8fz5` at all. Rejected.
3. **Chosen: bump to 18.9.0 + in-component patch module.** The component
   wraps `deebot_client.api_client.get_static_device_info` (the name
   `ApiClient` actually calls) and swaps the clean action on the returned
   `StaticDeviceInfo` for the `twunby` family. Small, reversible, and
   removed cleanly when upstream merges PR #1860 (guard: only patch when
   the current command is the legacy `Clean`).

## Constraints

- Target: user's HA Core 2026.12.2 / Python 3.14. Component base stays the
  2026.11.3 sources already in this repo; it loads there today.
- GPL-3.0: PR #1860 code is GPL-3.0-or-later, same as this repo. Keep the
  attribution comment.
- Live cleaning stays untested until the user runs it; the package must
  say so.

## Parts of the how

- `custom_components/ecovacs/t90_patch.py` — `CleanV2StopAndReturn`,
  `CleanRoomsV2`, `_clean_area`, class set, `apply_t90_clean_v2_patch()`.
- `controller.py` — call `apply_t90_clean_v2_patch()` in `__init__`;
  store `not_supported` device configs on the controller.
- `diagnostics.py` — include redacted `not_supported` devices.
- `manifest.json` — `deebot-client==18.9.0`, version `2026.11.3.2`.
- `requirements-test.txt` — `deebot-client==18.9.0`.
- Tests: `tests/test_t90_patch.py` plus the existing auth suite.
- Packaging: `dist/ecovacs-ha-2026.11.3-t90.zip` + `SHA256SUMS` update.

## Left to the builder

- Exact dataclass handling for the frozen `CapabilityClean` (use
  `dataclasses.replace`).
- README wording, within the facts above.
