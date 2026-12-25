#!/bin/bash
# Gets the two test browsers, trying three times. GitHub's download servers sometimes stall, and a stalled installer keeps a lock
# that blocks the next try, so it is stopped first. If they still cannot be had, the check uses the Chrome already on GitHub's machine:
# the site is always opened in a real browser before it goes online, and a slow download server does not hold back the day's update.
rm -f /tmp/chrome_only
printf 'Acquire::Retries "3";\nAcquire::http::Timeout "20";\nAcquire::https::Timeout "20";\nDPkg::Lock::Timeout "60";\n' | sudo tee /etc/apt/apt.conf.d/99patient > /dev/null
for n in 1 2 3; do
  if timeout -k 10 ${WAIT:-150} python -m playwright install --with-deps chromium webkit > /dev/null; then exit 0; fi
  echo "The browser download stalled (try $n of 3)"
  sudo pkill -x apt-get; sleep 5; sudo pkill -9 -x apt-get; sudo dpkg --configure -a > /dev/null; sleep 5
done
[ -x /usr/bin/google-chrome ] || { echo 'No browser to test with'; exit 1; }
echo '::notice::The Safari test was skipped this time, because its download stalled. Chrome was used'; touch /tmp/chrome_only
