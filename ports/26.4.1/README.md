# Visuals 26.4.1 port (unofficial)

This is the **first compatibility-only port**, not the later batch preview. The original repository's assets/ and source/ remain untouched. The unpacked modular resource-pack source in `assets/items/` is byte-identical to the contents of the original compatibility ZIP (9,200 files). Its original archive SHA-256 is recorded in `baseline-files.json`; a rebuilt ZIP has different archive metadata but the same entry contents.

Build with Python 3.9+ (standard library only):

    python ports/26.4.1/build.py

For experimental features on their feature branches, use `--feature sulfur-cube`, `--feature tropical-fish`, or `--feature entity-variants`. Features are **opt-in**, not part of the default build. The accepted egg samples and unapproved bucket alternatives are distinct. No untested experiment is merged into the compatibility pack by default.

Original artwork: Thanos / Visuals / Visual: Armor Trims. Original CC BY-SA 4.0 notice included in assets/items. Minecraft asset adaptations in experimental files are based on Minecraft Java 26.4.1; see feature documentation. New scripts in this directory are MIT licensed. Not an official Mojang or Thanos release. No Minecraft client tests have been run for these patches.
