# NXFusion Switch profiles

[profiles.json](profiles.json) is the NXFusion Core 6.2 data feed. Older clients can keep using the parent catalog. The file contains metadata only. Updates may add a new fingerprint for a known app. They cannot install code or turn a file check into a launch.

| Category | Profiles | Mobile action |
| --- | --- | --- |
| Games | Glow Grid, Tile Drift, Echo Pairs, Circuit Walk, Orbit Shift | Play the matching NXFusion game or share its individual IPA |
| Homebrew Apps | Input Monitor, Display Check | Open the mobile utility |
| Homebrew Apps · Package check | Bloxicon Switch 1.5.1 build 12 | Inspect the local NSP directory only |

The Bloxicon entry uses the supplied filename as a hint. Its build ID, package contents, and compatibility are unknown. The checker reads the PFS0 directory and, when present, a plain main NSO header. A matching filename cannot establish identity. This profile provides no launch or IPA export.

A shared-source profile requires a matching NRO module ID, size and SHA-256. The mobile build uses its own compiled code. Game moves come from the same A64 instructions in the Switch builds. Utilities use the input and display APIs of each platform.

The [source branch](https://github.com/lobenobeb-stack/NXFusion/tree/build/nxfusion-core-6.2/upstream-games/switch) contains the Switch build script and console UI. With DEVKITPRO set to an installation of devkitA64, libnx and switch-tools, run the following from that branch.

```sh
python3 upstream-games/switch/build.py /tmp/nxfusion-switch
```

The reference builds used GCC 16.1.0, libnx 4.12.0 and switch-tools 1.13.1. A different toolchain may produce different fingerprints. Review those before updating the feed. No game files are submitted by the mobile client.

On Switch, use the D-pad to move, A to select, X to restart, Y for a new board and + to exit. On mobile, choose Enter code to play the NX1 board displayed on Switch. Boards reset at midnight UTC on a new launch. These are development builds without physical-device test results.
