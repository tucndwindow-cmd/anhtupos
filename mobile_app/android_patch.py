from pathlib import Path
import re
import xml.etree.ElementTree as ET

manifest = Path("android/app/src/main/AndroidManifest.xml")
text = manifest.read_text(encoding="utf-8")

permissions = [
    '<uses-permission android:name="android.permission.INTERNET" />',
    '<uses-permission android:name="android.permission.CAMERA" />',
]
opening = re.search(r'<manifest\b[^>]*>', text, flags=re.DOTALL)
if not opening:
    raise RuntimeError("AndroidManifest.xml does not contain a valid <manifest> opening tag")
missing = [permission for permission in permissions if permission not in text]
if missing:
    insertion = "\n    " + "\n    ".join(missing)
    text = text[:opening.end()] + insertion + text[opening.end():]
if 'android:usesCleartextTraffic=' not in text:
    text = re.sub(r'<application\b', '<application android:usesCleartextTraffic="true"', text, count=1)
manifest.write_text(text, encoding="utf-8")
ET.parse(manifest)

# Flutter stable currently creates build.gradle.kts. Patch release signing so Codemagic's
# CM_KEYSTORE_* variables are used only in CI; local debug builds remain unaffected.
gradle_kts = Path("android/app/build.gradle.kts")
if gradle_kts.exists():
    gradle = gradle_kts.read_text(encoding="utf-8")
    marker = "// ANTU_POS_RELEASE_SIGNING"
    if marker not in gradle:
        android_pos = gradle.find("android {")
        if android_pos < 0:
            raise RuntimeError("Cannot find android block in build.gradle.kts")
        insert_pos = android_pos + len("android {")
        signing_block = r'''

    // ANTU_POS_RELEASE_SIGNING
    signingConfigs {
        create("release") {
            if (System.getenv("CI") == "true") {
                storeFile = file(System.getenv("CM_KEYSTORE_PATH"))
                storePassword = System.getenv("CM_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("CM_KEY_ALIAS")
                keyPassword = System.getenv("CM_KEY_PASSWORD")
            }
        }
    }
'''
        gradle = gradle[:insert_pos] + signing_block + gradle[insert_pos:]

        release_pattern = re.compile(r'(getByName\("release"\)\s*\{)', re.MULTILINE)
        match = release_pattern.search(gradle)
        if match:
            pos = match.end()
            gradle = gradle[:pos] + '\n            signingConfig = signingConfigs.getByName("release")' + gradle[pos:]
        else:
            # New Flutter templates usually contain buildTypes { release { ... } }.
            release_pattern = re.compile(r'(release\s*\{)', re.MULTILINE)
            match = release_pattern.search(gradle)
            if not match:
                raise RuntimeError("Cannot find release build type in build.gradle.kts")
            pos = match.end()
            gradle = gradle[:pos] + '\n            signingConfig = signingConfigs.getByName("release")' + gradle[pos:]
        gradle_kts.write_text(gradle, encoding="utf-8")
else:
    raise RuntimeError("android/app/build.gradle.kts was not generated")

print("Android configured: Camera, Internet, LAN HTTP and Codemagic release signing.")
