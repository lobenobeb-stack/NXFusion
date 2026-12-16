# NXFusion Mobile | Signed player preview

We changed how NXFusion launches games on iOS. The on-device builder prepares
a game for export. The installed player loads its own embedded game framework.
We keep the player marked pending until Apple's signature checks pass and the
phone reports advancing engine frames. This preview uses the pinned iBuilder
engine. Its Cargo package version of 0.1.0 alone cannot identify an engine build.

## For developers

1. Use the NXFusion Mobile workflow to prepare the builder candidate. Its
   ad hoc IPA is an intermediate artifact. Extract it with Apple's ditto on a
   Mac with Xcode, then use the first command below with the unpacked app.
2. Prepare the game on the phone. Export its player IPA with shaders. Extract
   it to a different directory on the Mac. Use the second command with the
   player's own profile. Keep game data and signing material off public runners.
3. Unlock the paired phone with Developer Mode enabled. Start playback if
   prompted during the launch check. The check polls for a unique receipt
   written only when the linked Core arithmetic and event test passes and the engine frame counter advances during this launch.

```sh
python3 mobile/device.py Builder/Payload/*.app builder.mobileprovision "$CERT_SHA1" "$UDID"
python3 mobile/device.py Player/Payload/*.app player.mobileprovision "$CERT_SHA1" "$UDID" --player
```

Use the SHA-1 identifier of an Apple Development certificate whose private key
is in the Mac keychain. Each explicit development profile must match its bundle
ID, certificate, signing team and phone and allow increased memory. Both commands
install a temporary signed copy. They leave the input app unchanged. The player
command terminates any running instance before launching it.

We derive the framework ID from the pinned engine revision, host digest, shader
chain, generated Core code, patched engine sources and packaging revision. Missing or mismatched IDs require rebuilding and
exporting again. Keep the same signing team and bundle ID and install over the
previous version to retain the app container. Back up saves before testing.
We invalidate generated code separately from saves, snapshots and settings.
Uninstalling deletes the app container. An unrelated iBuilder installation has
a separate container.

The device check measures startup only. Verify visible output, controls, saves
and an upgrade using a known save on the target phone. A game that requires
loading a generated Oodle decoder from writable storage cannot complete that
step on this path. A failed check, an ad hoc export or a green workflow alone
does not establish a playable game.
