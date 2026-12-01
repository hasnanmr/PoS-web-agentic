# Thinker for Android (Trusted Web Activity)

The Play Store app `app.thinker.pos` is a Trusted Web Activity: a thin Android shell that opens the
owner/staff web app (PWA, `admin/public/manifest.webmanifest`) full screen in Chrome. Owner and
staff use the same app; it reopens the area signed in last (`admin/src/app/launch.ts`).
The attendance tablet (`/tablet`, K0–K4) is **not** part of this app.

Web deploys reach app users at once. Build and upload a new `.aab` only when the package, icons,
colours, host, or Android settings change; bump `appVersionCode` (+ `appVersionName`) each time.

Only `twa-manifest.json` is tracked. The Android project, the `.aab`/`.apk` and **the keystore are
never committed** (`android/.gitignore`).

## One-time setup

1. Tools: JDK 17 and Node 20+. Bubblewrap downloads the Android SDK on first run.
   ```sh
   npm i -g @bubblewrap/cli
   ```
2. Upload key (keep the file and both passwords in the password manager; losing it means
   asking Google for an upload key reset):
   ```sh
   cd android
   keytool -genkeypair -v -keystore thinker-upload.keystore -alias thinker-upload \
     -keyalg RSA -keysize 2048 -validity 10000
   ```
3. Generate the Android project from the tracked manifest:
   ```sh
   bubblewrap update --skipVersionUpgrade
   ```
   If Bubblewrap asks for a fresh init instead, run
   `bubblewrap init --manifest https://<admin-host>/manifest.webmanifest`, answer with the
   values in `twa-manifest.json`, and keep the tracked file in sync with what it writes.

## Build

```sh
cd android
bubblewrap build          # → app-release-bundle.aab (upload) + app-release-signed.apk (test)
adb install app-release-signed.apk
```

## Digital Asset Links (no address bar)

Chrome only hides the URL bar when `https://<admin-host>/.well-known/assetlinks.json` lists the
SHA-256 fingerprint of the key that signed the installed app. nginx builds that file from the
Railway variable **`ANDROID_CERT_FINGERPRINTS`** on the admin service (no code change needed):

```
ANDROID_CERT_FINGERPRINTS="AA:BB:…:FF","11:22:…:99"
```

- Play App Signing (default): Play Console → *Test and release → App integrity → App signing* →
  copy **App signing key certificate SHA-256** (what Play-installed apps are signed with).
- Also add the upload key fingerprint (`keytool -list -v -keystore thinker-upload.keystore`) so
  the locally built `.apk` works while testing.
- Redeploy the admin service, then check:
  `curl https://<admin-host>/.well-known/assetlinks.json` and
  `adb shell pm get-app-links app.thinker.pos`.

If the address bar still shows, the fingerprint or package name does not match.

## Changing the domain

The host is in `twa-manifest.json` (`host`, `iconUrl`, `maskableIconUrl`, `webManifestUrl`,
`fullScopeUrl`). Moving from the Railway domain to a custom domain requires a new app release
(`bubblewrap update`, bump the version, build, upload), and `assetlinks.json` must be served on
the new domain. Prefer the custom domain before the first public release.

## Play Console

Account registration (personal vs company, D-U-N-S, fees), store listing, testers, and the
production release: see [PLAY-STORE-RELEASE.md](PLAY-STORE-RELEASE.md) (Bahasa Indonesia).
