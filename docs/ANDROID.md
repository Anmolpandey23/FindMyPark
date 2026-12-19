# FindMyPark Drive · Android field test

This test APK is for Android 10+. It is signed with a temporary test key and has not been tested on a physical phone. A rebuild uses a different key and requires uninstalling the older test build. Do not distribute as a production release.

## Using the local Mac server

1. Keep FindMyPark running on the Mac. Use Android SDK Platform Tools on the Mac with your own test phone connected over USB and USB debugging authorized. Install the APK and forward the phone's local port to the Mac. From the folder containing this APK run

        adb install FindMyPark-Drive-test.apk
        adb reverse tcp:3000 tcp:3000

2. On the phone, open http://127.0.0.1:3000/ in a browser. This address works only with the USB forwarding above. Keep USB connected. For an untethered drive, the same frontend and API must be hosted at a trusted HTTPS origin reachable from the phone. No public server was provisioned.
3. Open the map. Enable movement consent in Privacy. Select one parking area. Open Android background detection and create and copy a private pairing code. This revokes the previous pairing. Never share codes or paste them into chat.
4. Before driving, open FindMyPark Drive, paste your code, clear the clipboard, and tap Allow and start GPS sharing. Allow precise location while using the app and notifications. Check that the notification shows the correct area before closing either window. Browser detection can stay off. No registration of the phone for permanent tracking is required.
5. Tap Stop on the notification or in the app to end local detection. Revoke Android access in the web app to invalidate the code immediately. Signing out, deleting movement data or withdrawing consent also invalidates the code. The phone checks every minute. If offline during Stop, revoke the code from the web app as well.

## Session limits

The visible foreground service is designed to keep running with the activity closed or the screen locked. Force-stop, reboot, lost connection, OS process termination, disabled GPS, notification denial or eight hours since pairing can end the session. It does not start itself on reboot. Some phones apply additional battery management. Pair again to restart. No iPhone app is included.

Only the paired area is monitored. Coordinates are processed locally. An authenticated check runs every minute and possible transitions are sent when detected. The server stores the latest area, recent transitions and timestamps per browser session. Activity expires after ten minutes and is swept within another five. Pairing data is stored for up to eight hours plus the sweep interval. No raw path is uploaded by this companion. The separate browser raw movement feature has a different policy.

## Reading the map

The open map checks for updates every five seconds. Purple arrows indicate possible arrivals (↓), departures (↑) or both (↕), with at least three browser sessions per direction in ten minutes. Zoom in to see individual markers. GPS cannot distinguish a passenger, a nearby traffic stop or an adjacent lot reliably.

A purple ≈ badge shows estimated free spaces. Green indicates a positive estimate and red indicates zero. An open, reviewed public area needs verified capacity and a reliable measurement less than ten minutes old. One consented driver transition after that measurement can update the public estimate. The estimate adds departures and subtracts arrivals from the last measured free spaces. Inconsistent totals are suppressed. A newer measurement resets the starting point. Transitions before that count no longer contribute. No estimate is used for legal approval, ranking, reservations or red/green measured markers. The current Nagpur community records have no qualifying baseline.

## Field checks still needed

With a passenger handling the phone, check notification persistence after screen lock and closing the activity. Approach the selected point at driving speed, remain stationary near it for over three minutes, walk away, return and drive beyond 130 metres. Compare timestamps with independent counts. Verify revocation, weak GPS and loss of network. Never interact with the phone while driving. Remove USB forwarding with adb reverse --remove tcp:3000 when done.
