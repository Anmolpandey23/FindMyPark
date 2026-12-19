#!/bin/bash
set -eu
cd "$(dirname "$0")"
B="${BUILD_TOOLS:-${ANDROID_HOME:-}/build-tools/35.0.0}"
J="${ANDROID_JAR:-${ANDROID_HOME:-}/platforms/android-35/android.jar}"
D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT
mkdir "$D/classes"
javac --release 11 -cp "$J" -d "$D/classes" src/*.java
"$B/d8" --lib "$J" --min-api 29 --output "$D" "$D"/classes/in/findmypark/motion/*.class
"$B/aapt2" compile --dir res -o "$D/res.zip"
"$B/aapt2" link -I "$J" --manifest AndroidManifest.xml -o "$D/app.apk" "$D/res.zip"
(cd "$D" && zip -q app.apk classes.dex)
"$B/zipalign" -f 4 "$D/app.apk" "$D/aligned.apk"
keytool -genkeypair -storepass android -keypass android -keystore "$D/test.jks" -alias test -keyalg RSA -keysize 2048 -validity 365 -dname "CN=FindMyPark Local Test"
"$B/apksigner" sign --ks "$D/test.jks" --ks-pass pass:android --out "${1:-drive-test.apk}" "$D/aligned.apk"
"$B/apksigner" verify --verbose "${1:-drive-test.apk}"
