#!/bin/bash
# Runs on the simulated Android phone.
set -x; A=ca.yourbelleville.app; mkdir -p out; adb shell settings put global hide_error_dialogs 1; sleep 20
adb install -r android/app/build/outputs/apk/debug/app-debug.apk && adb shell pm grant $A android.permission.POST_NOTIFICATIONS
adb logcat -c; adb shell am start -W -n $A/.MainActivity; sleep 2; adb exec-out screencap -p > out/android-0-start.png
for i in $(seq 1 60); do [ -s report.json ] && break; sleep 2; done; sleep 1; adb exec-out screencap -p > out/android-1-street.png
adb shell input swipe 540 1700 540 400 500; sleep 2; adb exec-out screencap -p > out/android-2-scrolled.png
adb shell dumpsys alarm | grep -c "$A" | sed 's/^/alarms set by the app: /'
adb shell input keyevent 4; sleep 2; adb shell dumpsys activity activities | grep -m1 -i "ResumedActivity"
# offline
adb shell am force-stop $A; adb shell svc wifi disable; adb shell svc data disable; sleep 4; adb shell am start -n $A/.MainActivity; sleep 12; adb exec-out screencap -p > out/android-3-offline.png
adb logcat -d | grep -iE "FATAL|AndroidRuntime|Capacitor/Console|Capacitor.*Error" | tail -40 > out/android-log.txt; cat out/android-log.txt; cp report.json out/android-report.json; true
