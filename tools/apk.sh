#!/bin/bash
# Builds an APK for Android (64-bit, Android 7 or newer) from a copy of the project; the project itself stays as it is.
#
#   tools/apk.sh out.apk [work folder]
#
# The copy goes into the work folder (default: build/apk). The first time Godot converts the textures for phones there, which takes
# some minutes; with the same folder again it is quick. Needs Godot 4.8 with its export templates installed, Python 3, a JDK, and
# apksigner and adb (Debian, Ubuntu: apt install apksigner adb).
#
# The shaders are translated for the phone's renderer while the APK is packed (Godot's Shader Baker), so that the first start on the
# phone doesn't have to. For that Godot needs a graphics driver with Vulkan; one that calculates in software will do (apt install
# mesa-vulkan-drivers), and without a screen also xvfb-run (apt install xvfb). If there is none, the APK works all the same.
#   GODOT       the Godot program (default: godot)
#   KEY         the signing key (default: <work folder>/key.jks, made if it is not there). A phone takes an update only if it is signed
#   KEY_PASS    with the same key as before, so keep it - but not in the repository. (password; default: android)
#   VERSION     what the phone shows (default: the project's version); CODE: a whole number that goes up with every update
#               (default: the one in export_presets.cfg, preset "Android", where all the other settings are, too)
set -e
[ -n "$1" ] || { sed -n '2,15p' "$0"; exit 1; }
here=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$(dirname "$1")"
out=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
work=${2:-$here/build/apk}
mkdir -p "$work/project" "$work/config/godot"
work=$(cd "$work" && pwd)
touch "$work/.gdignore"                  # (if it lies in the project: nothing in here is part of it)
godot=${GODOT:-godot}
key=${KEY:-$work/key.jks}
java=${JAVA_HOME:-$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")}

echo "1/4  copying the project"
cd "$here"
rm -rf "$work/project/scripts" "$work/project/scenes" "$work/project/android" "$work/project/tools"
cp -r scripts scenes project.godot "$work/project/"
mkdir -p "$work/project/tools"           # the houses' simple versions are made by this while their models are converted
cp tools/import_far.gd "$work/project/tools/"
cp -r tools/android "$work/project/tools/"      # (the icons)
cp -r -u assets "$work/project/"         # only what is newer: the converted textures stay
(cd "$work/project" && find assets -type f) | while read -r f; do [ -e "$f" ] || rm "$work/project/$f"; done
[ -d "$work/project/.godot" ] || { [ -d .godot ] && cp -r .godot "$work/project/"; } || true
cp export_presets.cfg "$work/project/"
[ -z "$VERSION" ] || sed -i "s/^version\/name=.*/version\/name=\"$VERSION\"/" "$work/project/export_presets.cfg"
[ -z "$CODE" ] || sed -i "s/^version\/code=.*/version\/code=$CODE/" "$work/project/export_presets.cfg"

echo "2/4  the signing key and the Android tools"
[ -f "$key" ] || keytool -genkeypair -noprompt -keystore "$key" -storepass "${KEY_PASS:-android}" -keypass "${KEY_PASS:-android}" \
	-alias game -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Red Banner" 2> /dev/null
sdk=${ANDROID_HOME:-$work/sdk}
if [ ! -d "$sdk/platforms" ]; then       # Godot wants to see an Android SDK; for this kind of build it only uses apksigner
	mkdir -p "$sdk/platform-tools" "$sdk/build-tools/36.1.0" "$sdk/platforms/android-36" "$sdk/cmdline-tools/latest"
	ln -sf "$(command -v adb)" "$sdk/platform-tools/adb"
	ln -sf "$(command -v apksigner)" "$sdk/build-tools/36.1.0/apksigner"
fi
cat > "$work/config/godot/editor_settings-4.8.tres" <<EOF
[gd_resource type="EditorSettings" format=3]

[resource]
export/android/java_sdk_path = "$java"
export/android/android_sdk_path = "$sdk"
EOF

echo "3/4  converting what is new"
export XDG_CONFIG_HOME="$work/config"
"$godot" --headless --path "$work/project" --import > "$work/import.log" 2>&1
python3 tools/android/tighter.py models "$work/project"

echo "4/4  packing and signing"
export GODOT_ANDROID_KEYSTORE_RELEASE_PATH="$key" GODOT_ANDROID_KEYSTORE_RELEASE_PASSWORD="${KEY_PASS:-android}"
GODOT_ANDROID_KEYSTORE_RELEASE_USER=$(keytool -list -keystore "$key" -storepass "${KEY_PASS:-android}" 2> /dev/null \
	| grep PrivateKeyEntry | head -1 | cut -d, -f1)
export GODOT_ANDROID_KEYSTORE_RELEASE_USER
rm -f "$out"
screen=()
[ -n "$DISPLAY$WAYLAND_DISPLAY" ] || screen=(xvfb-run -a -s "-screen 0 1280x720x24")
if [ "$BAKE" != 0 ] && { [ ${#screen[@]} = 0 ] || command -v xvfb-run > /dev/null; }; then
	"${screen[@]}" "$godot" --path "$work/project" --rendering-method mobile --rendering-driver vulkan --export-release Android "$out" \
		> "$work/export.log" 2>&1 || true
	[ -f "$out" ] && python3 -m zipfile -l "$out" 2> /dev/null | grep -q "shader_cache/SceneForwardMobileShaderRD" || rm -f "$out"
fi
if [ ! -f "$out" ]; then
	echo "     (without translated shaders: the first start on the phone will take longer)"
	"$godot" --headless --path "$work/project" --export-release Android "$out" > "$work/export.log" 2>&1 || true
fi
[ -f "$out" ] || { grep -A1 "^ERROR" "$work/export.log" | head; exit 1; }
python3 tools/android/tighter.py apk "$out" "$work/tight.apk"
apksigner sign --ks "$key" --ks-key-alias "$GODOT_ANDROID_KEYSTORE_RELEASE_USER" --ks-pass "pass:${KEY_PASS:-android}" \
	--min-sdk-version 24 --v4-signing-enabled false --out "$out" "$work/tight.apk"
rm -f "$out.idsig" "$work/tight.apk"
apksigner verify "$out" 2> /dev/null
echo "done: $out  ($(du -m "$out" | cut -f1) MB)"
