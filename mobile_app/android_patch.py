from pathlib import Path
import re
import xml.etree.ElementTree as ET

manifest = Path("android/app/src/main/AndroidManifest.xml")
text = manifest.read_text(encoding="utf-8")
permissions = [
    '<uses-permission android:name="android.permission.INTERNET" />',
    '<uses-permission android:name="android.permission.CAMERA" />',
    '<uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />',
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
features = [
    '<uses-feature android:name="android.hardware.camera" android:required="false" />',
    '<uses-feature android:name="android.hardware.camera.autofocus" android:required="false" />',
]
missing_features = [feature for feature in features if feature not in text]
if missing_features:
    insertion = "\n    " + "\n    ".join(missing_features)
    text = text[:opening.end()] + insertion + text[opening.end():]

manifest.write_text(text, encoding="utf-8")
ET.parse(manifest)

gradle_kts = Path("android/app/build.gradle.kts")
if not gradle_kts.exists():
    raise RuntimeError("android/app/build.gradle.kts was not generated")

gradle = gradle_kts.read_text(encoding="utf-8")
marker = "// ANTU_POS_RELEASE_SIGNING_V160"

# Remove the older ANTU POS signing block if this script is run on a reused Android folder.
gradle = re.sub(
    r'\n\s*// ANTU_POS_RELEASE_SIGNING\n\s*signingConfigs\s*\{.*?\n\s*\}\n',
    '\n',
    gradle,
    flags=re.DOTALL,
)
gradle = re.sub(
    r'\n\s*signingConfig\s*=\s*signingConfigs\.getByName\("release"\)',
    '',
    gradle,
)

if marker not in gradle:
    android_pos = gradle.find("android {")
    if android_pos < 0:
        raise RuntimeError("Cannot find android block in build.gradle.kts")
    insert_pos = android_pos + len("android {")
    signing_block = r'''

    // ANTU_POS_RELEASE_SIGNING_V160
    // Codemagic beta has no commercial keystore variables. Never force getenv() to be non-null.
    val antuKeystorePath = System.getenv("CM_KEYSTORE_PATH").orEmpty()
    val antuKeystorePassword = System.getenv("CM_KEYSTORE_PASSWORD").orEmpty()
    val antuKeyAlias = System.getenv("CM_KEY_ALIAS").orEmpty()
    val antuKeyPassword = System.getenv("CM_KEY_PASSWORD").orEmpty()
    val antuHasReleaseSigning = antuKeystorePath.isNotBlank() &&
        antuKeystorePassword.isNotBlank() &&
        antuKeyAlias.isNotBlank() &&
        antuKeyPassword.isNotBlank()

    signingConfigs {
        create("antuRelease") {
            if (antuHasReleaseSigning) {
                storeFile = file(antuKeystorePath)
                storePassword = antuKeystorePassword
                keyAlias = antuKeyAlias
                keyPassword = antuKeyPassword
            }
        }
    }
'''
    gradle = gradle[:insert_pos] + signing_block + gradle[insert_pos:]

    release_patterns = [
        re.compile(r'(getByName\("release"\)\s*\{)', re.MULTILINE),
        re.compile(r'(release\s*\{)', re.MULTILINE),
    ]
    match = None
    for pattern in release_patterns:
        match = pattern.search(gradle)
        if match:
            break
    if not match:
        raise RuntimeError("Cannot find release build type in build.gradle.kts")
    pos = match.end()
    conditional = '''
            // Beta falls back to Flutter debug signing; commercial CI uses the uploaded keystore.
            signingConfig = if (antuHasReleaseSigning) {
                signingConfigs.getByName("antuRelease")
            } else {
                signingConfigs.getByName("debug")
            }'''
    gradle = gradle[:pos] + conditional + gradle[pos:]

gradle_kts.write_text(gradle, encoding="utf-8")
print("Android configured: permissions, LAN HTTP, LAN HTTP, camera compatibility, safe beta signing and commercial keystore signing.")
