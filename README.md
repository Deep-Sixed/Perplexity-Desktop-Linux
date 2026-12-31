# Perplexity Desktop Linux

**Experimental DMG inspector. No working Linux package is available.**

This independent project checks whether the official Perplexity macOS disk image contains a desktop interface that can be repackaged for Linux. It does not run the Mac application, wrap the website, or use Perplexity CLI as a backend.

## What blocks the port?

[Version 26.51.2, build 199](reports/26.51.2.json) requires macOS 15 or later. On both x86_64 and arm64, the main executable and ComputerDesktopUI load AppKit and SwiftUI directly. Matching the processor architecture does not supply those Apple frameworks on Linux.

The [historical Codex Linux installer](https://github.com/ilysenko/codex-desktop-linux/blob/24e284f/install.sh) could move an Electron application to a Linux runtime. This image has no Electron framework or ASAR archive. Its four HTML files support math, diagrams and Office previews. None is a standalone desktop interface. Packaging these files in a DEB would leave the application unable to start.

A viable port would need a portable UI and runtime from upstream, or a compatible implementation of the native dependencies. The inspector can check new releases for changes.

## Reproduce on Linux

Use Python 3.10+ and 7-Zip with DMG and HFS support. Download the [official image](https://macos-download.perplexity.ai/Perplexity.dmg) locally. The URL tracks the latest version, so compare the SHA-256 with the report before comparing results.

```sh
python3 -m unittest -v
python3 inspect_dmg.py Perplexity.dmg
python3 inspect_dmg.py --check Perplexity.dmg
```

The inspector reads archive metadata and selected Mach-O files through 7-Zip. It reports selected required frameworks from LC_LOAD_DYLIB commands, not every dependency. No bundled software is executed. The digest identifies the file and does not authenticate the publisher.

A successful inspection exits 0. Inspection errors exit 1. With --check a completed inspection exits 2 because this project has no supported package target. A manual-review finding does not establish compatibility.

No vendor binaries are included. This project is unaffiliated with Perplexity.
