"""Inspect Perplexity's macOS application on Linux without running it."""
import argparse
import hashlib
import json
import plistlib
import shutil
import struct
import subprocess
import sys
from pathlib import Path

CONTENTS = "Perplexity.app/Contents/"
UI = "Frameworks/ComputerDesktopUI.framework/Versions/A/ComputerDesktopUI"


def dependencies(binary):
    """Return direct, required dylibs for every 64-bit Mach-O slice."""
    if binary[:4] == b"\xca\xfe\xba\xbe":
        count = struct.unpack_from(">I", binary, 4)[0]
        if not 1 <= count <= 32:
            raise ValueError("Invalid architecture count")
        slices = []
        for i in range(count):
            _, _, offset, size, _ = struct.unpack_from(">5I", binary, 8 + 20*i)
            if offset + size > len(binary):
                raise ValueError("Truncated slice")
            slices.append(memoryview(binary)[offset:offset+size])
    else:
        slices = [memoryview(binary)]
    result = {}
    for data in slices:
        magic, cpu, _, _, count, length, _, _ = struct.unpack_from("<8I", data)
        if magic != 0xfeedfacf or length + 32 > len(data):
            raise ValueError("Unsupported or truncated Mach-O header")
        arch = {0x1000007: "x86_64", 0x100000c: "arm64"}.get(cpu, hex(cpu))
        libraries = set()
        pos = 32
        for _ in range(count):
            cmd, size = struct.unpack_from("<II", data, pos)
            if size < 8 or pos + size > 32 + length:
                raise ValueError("Invalid load command")
            if cmd == 12:  # LC_LOAD_DYLIB
                start = struct.unpack_from("<I", data, pos + 8)[0]
                if not 24 <= start < size:
                    raise ValueError("Invalid library name offset")
                name = bytes(data[pos+start:pos+size]).split(b"\0", 1)[0].decode()
                if ".framework/" in name:
                    libraries.add(name.split(".framework/")[0].split("/")[-1])
            pos += size
        if pos != length + 32 or arch in result:
            raise ValueError("Inconsistent Mach-O layout")
        result[arch] = sorted(libraries & {"SwiftUI", "AppKit", "WebKit", "ComputerDesktopUI"})
    return result


def inspect(path):
    tool = shutil.which("7zz") or shutil.which("7z")
    if not tool:
        raise ValueError("Install 7-Zip with DMG and HFS support")
    path = str(path.resolve())

    def run(*args):
        return subprocess.check_output([tool, *args], timeout=180)

    lines = run("l", "-slt", "-ba", path).decode().splitlines()
    files = {line[7:] for line in lines if line.startswith("Path = ")}
    roots = [f[:-10] for f in files if f.endswith(CONTENTS + "Info.plist")
             and f.count(".app/") == 1]
    if len(roots) != 1:
        raise ValueError("Expected a single Perplexity application")
    root = roots[0]

    def read(member):
        return run("x", "-so", "-spd", path, root + member)

    info = plistlib.loads(read("Info.plist"))
    if info["CFBundleExecutable"] != "Perplexity":
        raise ValueError("Unexpected main executable")
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024*1024), b""):
            digest.update(chunk)
    binaries = {"Perplexity": dependencies(read("MacOS/Perplexity"))}
    if root + UI in files:
        binaries["ComputerDesktopUI"] = dependencies(read(UI))
    members = [f[len(root):] for f in files if f.startswith(root)]
    return {
        "version": info["CFBundleShortVersionString"], "build": info["CFBundleVersion"],
        "minimum_macos": info.get("LSMinimumSystemVersion"), "sha256": digest.hexdigest(),
        "selected_required_frameworks": binaries,
        "electron_framework": any("Electron Framework.framework" in f for f in members),
        "asar": sorted(f for f in members if f.endswith(".asar")),
        "html": sorted(f for f in members if f.endswith(".html")),
        "status": "unsupported" if any("AppKit" in libs or "SwiftUI" in libs
                                      for libs in binaries["Perplexity"].values())
                  else "manual-review",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--check", action="store_true", help="Exit 2 if no Linux build is available")
    args = parser.parse_args()
    try:
        report = inspect(args.image)
    except (OSError, ValueError, KeyError, struct.error, subprocess.SubprocessError,
            plistlib.InvalidFileException) as error:
        print(f"Inspection failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 2 if args.check else 0  # No supported build target yet.


if __name__ == "__main__":
    sys.exit(main())
