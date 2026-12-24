#!/bin/bash
# Runs on the simulated iPhone.
set -x; A=ca.yourbelleville.app; mkdir -p out; D=$(xcrun simctl list devices available -j | python3 -c "
import json,sys;d=json.load(sys.stdin)['devices'];L=[x for k in sorted(d) if 'iOS' in k for x in d[k] if x['name'].startswith('iPhone') and 'SE' not in x['name']];print(L[-1]['udid'])"); xcrun simctl list devices | grep $D
xcrun simctl boot $D; xcrun simctl bootstatus $D -b; xcrun simctl status_bar $D override --time 9:41 || true; xcrun simctl install $D build/Build/Products/Debug-iphonesimulator/App.app; xcrun simctl launch $D $A; sleep 3; xcrun simctl io $D screenshot out/ios-0-start.png
for i in $(seq 1 60); do [ -s report.json ] && break; sleep 2; done; sleep 2; xcrun simctl io $D screenshot out/ios-1-street.png; cp report.json out/ios-report.json; true
