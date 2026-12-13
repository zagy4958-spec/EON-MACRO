"""Build the Microsoft Store package (dist/EON.msix) from dist/EON.exe. Windows only.

IDENTITY, PUBLISHER and PUBLISHER_NAME must match Partner Center's
"Product identity" page before the package is submitted.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from xml.sax.saxutils import quoteattr

from PIL import Image

IDENTITY = "EON.MacroRecorder"
PUBLISHER = "CN=EON-Test"
PUBLISHER_NAME = "EON"
DISPLAY_NAME = "EON Macro Recorder"
VERSION = "1.1.1.0"  # the Store requires the last number to be 0

ROOT = Path(__file__).resolve().parents[1]

MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
  IgnorableNamespaces="uap rescap">
  <Identity Name={identity} Publisher={publisher} Version="{version}" ProcessorArchitecture="x64"/>
  <Properties>
    <DisplayName>{display}</DisplayName>
    <PublisherDisplayName>{publisher_name}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.26100.0"/>
  </Dependencies>
  <Resources><Resource Language="en-us"/></Resources>
  <Applications>
    <Application Id="EON" Executable="EON.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="{display}" Description="Macro recorder and auto clicker"
        BackgroundColor="transparent" Square150x150Logo="Assets\\Square150x150Logo.png"
        Square44x44Logo="Assets\\Square44x44Logo.png"/>
    </Application>
  </Applications>
  <Capabilities><rescap:Capability Name="runFullTrust"/></Capabilities>
</Package>
"""


def makeappx() -> str:
    kits = Path(r"C:\Program Files (x86)\Windows Kits\10\bin")
    found = sorted(kits.glob(r"10.*\x64\makeappx.exe"))
    if not found:
        raise SystemExit("makeappx.exe not found: install the Windows SDK")
    return str(found[-1])


def main() -> None:
    stage = ROOT / "build" / "msix"
    shutil.rmtree(stage, ignore_errors=True)
    (stage / "Assets").mkdir(parents=True)
    shutil.copy(ROOT / "dist" / "EON.exe", stage / "EON.exe")
    master = Image.open(ROOT / "eon" / "assets" / "eon-1024.png").convert("RGBA")
    for name, size in (("StoreLogo", 50), ("Square44x44Logo", 44), ("Square150x150Logo", 150)):
        master.resize((size, size), Image.LANCZOS).save(stage / "Assets" / f"{name}.png")
    (stage / "AppxManifest.xml").write_text(MANIFEST.format(
        identity=quoteattr(IDENTITY), publisher=quoteattr(PUBLISHER), version=VERSION,
        display=DISPLAY_NAME, publisher_name=PUBLISHER_NAME), encoding="utf-8")
    subprocess.run([makeappx(), "pack", "/o", "/d", str(stage), "/p", str(ROOT / "dist" / "EON.msix")],
                   check=True)


if __name__ == "__main__":
    main()
