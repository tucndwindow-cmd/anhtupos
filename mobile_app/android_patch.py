from pathlib import Path
import re
import xml.etree.ElementTree as ET

manifest = Path("android/app/src/main/AndroidManifest.xml")
text = manifest.read_text(encoding="utf-8")

permissions = [
    '<uses-permission android:name="android.permission.INTERNET" />',
    '<uses-permission android:name="android.permission.CAMERA" />',
]

# Insert permissions immediately after the opening <manifest ...> tag.
opening = re.search(r'<manifest\b[^>]*>', text, flags=re.DOTALL)
if not opening:
    raise RuntimeError("AndroidManifest.xml does not contain a valid <manifest> opening tag")

missing = [permission for permission in permissions if permission not in text]
if missing:
    insertion = "\n    " + "\n    ".join(missing)
    text = text[:opening.end()] + insertion + text[opening.end():]

# Enable HTTP only for the local LAN server used by AN TU POS.
if 'android:usesCleartextTraffic=' not in text:
    text = re.sub(
        r'<application\b',
        '<application android:usesCleartextTraffic="true"',
        text,
        count=1,
    )

manifest.write_text(text, encoding="utf-8")

# Validate the final XML now so Codemagic fails here with a clear message.
ET.parse(manifest)
print("AndroidManifest.xml is valid. Camera, Internet and LAN HTTP are configured.")
