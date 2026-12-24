# Your Belleville

A plain-language guide to Belleville, Ontario: My Street, Events, Politics and Safety.

## What updates by itself

| Page | Updates |
| --- | --- |
| Buses | Live positions every 20 seconds. The timetable is checked twice a day |
| Today in Belleville | Weather, roads, news and alerts, every 5 to 15 minutes |
| Safety | Within about an hour of a new police brief, 8 am to 6 pm, and twice a day in any case. From the Belleville Police news feed |
| Events | Twice a day, from the Empire Theatre, the Belleville Senators and Loyalist College. Library, Downtown Belleville and Bay of Quinte events are added by hand in `public/events.json` |
| Safety, yearly score | Once a year, in July. Add the new Statistics Canada numbers to `public/crime.json` |
| Big Questions | Crime every three months, when the police board gets its quarterly report. The rest about once a year. Edit `public/ask.json` |
| Help | By hand. Re-check every phone number and hour at least every three months, then edit `public/help.json` |
| My Street, Politics | By hand. Replace the matching `.json` file in `public/` |

## How it stays up

- `scripts/build.py` runs each updater on its own. If one fails, the last good copy (kept on the `data` branch) stays online and the others carry on.
- `scripts/check_site.py` checks every file and script before a release. If anything is wrong, the release stops and the live site does not change.
- `scripts/health.py` looks at the live site every two hours. If something is wrong twice in a row, it opens a GitHub issue, which emails the owner. The issue closes itself when it is fixed.
- The Cloudflare worker starts the alert check every 5 minutes, the health check every 2 hours, and the daily update if it has not run for 26 hours.
- To go back to an older copy of the data, use the history of the `data` branch. To undo a change to the site, revert the commit on `main`.

## Turning it on

1. Put these files in a GitHub repository, on the `main` branch. GitHub Pages is free for public repositories.
2. In **Settings > Pages**, set **Source** to **GitHub Actions**.
3. In **Actions**, open **Update and deploy** and press **Run workflow**.
4. For your own domain, add it in **Settings > Pages > Custom domain**, then follow GitHub's steps at the company you bought it from.

Search engines may list the site. Each tab has its own address (`/events/`, `/buses/`, `/politics/`, `/safety/`, `/help/`) with its own title and description, listed near the top of `public/index.html`. `scripts/make_pages.py` makes those pages, `sitemap.xml` and `robots.txt` on every release. Older links with a `#` still work.

## Emergency alerts

`.github/workflows/alerts.yml` asks GitHub to check the alerts mailbox every 5 minutes, and posts real Belleville Alerts on the site. GitHub often runs timers late, so `today.yml` is a second timer for the same checks. The site shows when the mailbox was last read. It only reads the mailbox. It never deletes, marks or sends anything.

1. Use a mailbox that is only for alerts. Gmail and Yahoo both work. For Gmail, turn on 2-Step Verification, then create an app password at https://myaccount.google.com/apppasswords. For Yahoo, use **Create app password** under Account Security. Do not use the account's normal password.
2. In the GitHub repository, open **Settings > Secrets and variables > Actions**. Under **Secrets**, add `MAIL_USER` (the full email address) and `MAIL_APP_PASSWORD`. Never put the password in a file, a chat or an email.
3. On the same page, under **Variables**, add `ALERTS_ON` with the value `yes`.
4. In **Actions**, open **Check for emergency alerts** and press **Run workflow**. It should say `0 showing`.
5. Wait for the City's next announced test and check that the email reaches the inbox. Test messages are not shown on the site.

An alert shows for 72 hours, or 12 hours for a message saying it is over. To take one down sooner, delete the email and empty the trash, then run the check again.

If GitHub emails you that a check failed because an email could not be proven to come from belleville.ca, the site did not show it. It may be a fake, or the City's sending service may not be set up the way the check expects. Read the email and fix the check before relying on it.

This is a backup, not a replacement for signing up. GitHub can run late or skip a check, and nobody sees a pop-up unless the site is open.

## Today in Belleville

Both timers also update this section when it is 12 or more minutes old. The job reads weather, road closures, school bus notices and local headlines, then saves them for the site. It is off until you add the variable `TODAY_ON` with the value `yes`.

AI summaries are optional. To turn them on, make a key at https://platform.claude.com, set a low monthly spending limit there, and add the key in **Settings > Secrets and variables > Actions** as a secret named `ANTHROPIC_API_KEY`. Never put it in a file, a chat or an email.

- It uses Claude Haiku, the cheapest Claude model, and only for a weather notice or story it has not seen before. It stops at 40 a day.
- A summary is thrown out if it has a number, day or date that is not in the source, copies the story, or has a link in it. The official wording or a plain link shows instead.
- Red weather warnings are never summarized.
- Stories about crime, courts and deaths are left out.
- The checks cannot catch every mistake. Each summary is labelled and links to its source.

## If a day fails

The live site stays as it was, and the date on the Safety page stops moving. Open the failed run in **Actions** to read the reason. If it says the police site did not answer normally, contact the police service instead of working around it.

GitHub pauses scheduled jobs in a public repository after 60 days with no changes to the files. Any small edit, or turning the workflow back on in **Actions**, starts it again.

## Privacy rules in the script

- Names, ages, charges and story text are never saved.
- Family and partner violence, sexual offences, and reports about children or health are only counted.
- Reports the script cannot sort are only counted.
- Nothing older than 30 days is kept. The daily file is not saved in the repository.

## Live bus relay (`worker/`)
A small Cloudflare Worker that reads Belleville Transit's live feed, keeps only Belleville's buses, and passes them to the site at `/buses.json`.
It is deployed from the `worker` folder. If it stops, the site shows timetable times instead.

## Second look at the police briefs
`scripts/update_police.py` reads only incidents. `scripts/review_police.py` then looks at everything else in the same briefs, such as surveys, programs and scam warnings, and saves the useful ones to `notices.json`.
Anything about a case or a person is dropped by a word list before the AI sees it. The run's log lists what was added and what was left out.

## Add an Event

Residents can send in an event from the Events page. The worker (`worker/events.js`) checks the form, emails a link to confirm the address, asks the agent for an opinion, and holds the event for the owner on the dashboard at `/stats`. Approved events reach the site through `scripts/update_events.py`.

- The rules the agent follows are in `worker/moderation.js`. Edit that text to change them.
- The form stays hidden until the worker has a secret named `RESEND_KEY` (for sending email). `ANTHROPIC_API_KEY` adds the agent's opinion. A variable `EVENTS_AUTO` set to `yes` lets the agent publish and refuse by itself.
- Contact details stay in the worker's database, are never put in this repository, and are deleted 30 days after the event.

## Tests

Every change and every daily update is tested before it goes online. If a test fails, nothing is released and the site keeps showing the last good version. The health check then opens an issue.

- `scripts/check_site.py` checks that every data file is complete and every script is valid.
- `tests/site_test.py` opens every page in Chrome's and Safari's engines, at phone and computer sizes, presses every button, fills in the Add an Event form, plants code inside an event to prove it cannot run, and takes each file away in turn to prove the site stays up. Nothing outside is contacted.
- `tests/worker_test.py` runs the worker on the test machine with a stand-in for email and the AI. It covers the whole Add an Event flow, bad and hostile entries, the daily limits, what the public can and cannot read, the visit counter and the dashboard password lock.

To run them yourself: `pip install playwright && playwright install chromium webkit`, then `python tests/site_test.py` and `python tests/worker_test.py` (needs Node).

## Kinds of event

Every event in `public/events.json` has one of these as its `cat`, spelled exactly like this: Music & shows, Seasonal & markets, Sports, Kids & family, Art & film, Classes & talks, Clubs & social, Food & drink, Health & outdoors, Community & causes (fundraisers, town meetings, volunteer days, memorials, events run by faith groups), Other (only when nothing else fits). The same list is in `public/index.html`, `worker/events.js` and `scripts/update_events.py`. All eleven may be used, even one with no events yet. `scripts/check_site.py` stops a release if an event uses anything else.

## Police requests for help
`scripts/update_police.py` also finds posts where police ask the public for information, video or help identifying someone. They show on the Safety page in police's own words, with the names and photos police chose to share, and nothing added. No AI touches them.
- They come from the police feed at every update, so if police edit or remove a post, our copy changes too.
- They drop off after 45 days, or 14 for a missing person, and sooner if a later post says the person was found.
- For children and teenagers we show only a link to the police post.
- Photos are copied to `public/ph/` at each update by `scripts/police_photos.py` and leave with their case. They are never saved in this repository, and search engines are told not to list them.
- To take one down by hand, add its `id` from `police.json` to a list in `data/police_skip.json`, like `["8dbc88e0"]`.
