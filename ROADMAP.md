# Roadmap: Dec 20, 2026 to May 2, 2027 (v4.0)

Approved by JC on Dec 19, 2026. One Dev build every Sunday, one item each.

| Dev build | Date | Item | Status |
|---|---|---|---|
| 1.4.1 | Sun Dec 20 | Code cleanup, Report a problem, full screen widgets, Hue sensors + Health check light | On dev Dec 20, 2026 |
| 1.4.2 | Sun Dec 27 | Overlap warnings + 7 small updates (+ What's new popup fix) | On dev Dec 27, 2026 |
| 1.4.3 | Sun Jan 3 | Safety and fixes: privacy and security, calendar and email reliability, fuller month view, one command for all tests | Ready on next |
| 2.0 | Sun Jan 10 | v2.0: Widget modules + resize by dragging sides and corners (resizing steps 1 and 2) | Planned |
| 2.0.1 | Sun Jan 17 | Add and remove widgets, compact views, Reset layout (resizing step 3) + text size and evening dimming (moved from 1.4.3) | Planned |
| 2.0.2 | Sun Jan 24 | Lights groundwork: one light system layer, "Which lights do you have?" in Settings, LIFX + lights follow night mode | Planned |
| 2.0.3 | Sun Jan 31 | Build your own widgets + photo frame when idle | Planned |
| 3.0 | Sun Feb 7 | v3.0: one Lights widget for every light system (Hue, LIFX, TP-Link Kasa/Tapo, Home Assistant), build your own widgets finished, polish | Planned |
| 3.1 | Sun Feb 14 | Phone page | Planned |
| 3.2 | Sun Feb 21 | Email confirmations + reply to correct an event | Planned |
| 3.3 | Sun Feb 28 | Chore chart widget + birthdays and anniversaries, morning briefing (moved from 1.4.3) | Planned |
| 3.4 | Sun Mar 7 | Second screen with its own layout | Planned |
| 3.5 | Sun Mar 14 | Two-way editing of Google and iCloud events | Planned |
| 3.5.1 | Sun Mar 21 | Fixes only (no new features) | Planned |
| 3.5.2 | Sun Mar 28 | Fixes only (no new features) | Planned |
| 3.6 | Sun Apr 4 | Split the server into modules | Planned |
| 3.7 | Sun Apr 11 | Settings PIN + set up from your phone | Planned |
| 3.8 | Sun Apr 18 | Leave-by times + person view | Planned |
| 3.9 | Sun Apr 25 | Light scenes tied to events (opt-in) + accessibility | Planned |
| 4.0 | Sun May 2 | v4.0: Say it or type it, plus polish | Planned |

**Live now: 1.4.2**, published Dec 28, 2026 with JC's go-ahead in chat, because Live 1.4 had security holes and dropped Settings changes.

**Live milestones** (approved by JC on Dec 20, 2026): the Sunday run promotes one build to Live on these dates, only if no open GitHub issue from JC is about that build or the Live build:

| Sunday | Promote to Live |
|---|---|
| Jan 24, 2027 | 2.0.1 |
| Feb 14, 2027 | 3.0 |
| Mar 28, 2027 | 3.5.1 (the latest fix build after the fix week) |
| May 9, 2027 | 4.0 |

Condensed by JC on Dec 20, 2026 from six weekly builds to four; nothing was dropped. The features that had no date were spread across the builds the same day (approved by JC). On Dec 28, 2026 JC made 1.4.3 a safety and fixes build; its features moved to 2.0.1 and 3.3. Version 2.0 starts with the first big feature, widget modules (Jan 10); Dev builds after it are 2.0.x until v3.0 on Feb 7. Each row's version is the one to use. Each Planned row is one Sunday build and includes everything listed in its section below.

## The items

The Dev build first published as "1.5" is retired: its changes (What's new popup, patch notes in Settings) ship in 1.4.1.

### 1.4.1: Code cleanup, Report a problem, full screen widgets, Hue sensors + Health check light
- **Full screen widgets (done):** tap the background of a side card to fill the screen with it; X, a tap outside or 2 idle minutes go back. Weather keeps its forecast tap; the calendar doesn't expand.
- **Hue sensors (done):** a Sensors section in the Lights widget; motion sensors can be turned on or off, switches show info only; lights not in a room are shown; All off becomes All on when every light is off.
- **Report a problem (done, Dev builds only):** a bug button on the toolbar makes a QR code that opens a filled-in GitHub issue on a phone; names, links and email addresses are taken out; a copy stays on the tablet. Hidden on Live builds.
- **Cleanup (done):** shared helpers for data files, press and hold, filters and the Inbox count; one place decides what only the tablet may open (the email test endpoint is now tablet-only too); unused styles, translations and code removed; clean default settings; shorter README.
- **Health check light:** a small dot in the toolbar that stays hidden while everything works and turns amber when something stops: a calendar that can't refresh, the email inbox (sign-in or connection), weather, flights, the Hue bridge, or the update check. Tap it for a list of what's wrong, since when, and what to try.
- Done when: unplugging the network or breaking a calendar link turns the light amber within a few minutes, and it clears by itself when fixed.

### 1.4.2: Overlap warnings + small updates
- **Overlap warnings (done):** when one person has two timed events at the same time, both get a small warning mark in day view and the day gets a mark in month view. Tapping either event shows "Overlaps with ...".
- Ignores all-day events, quiet calendars, Everyone events, and duplicates that are already merged into one.
- On by default; a switch in Settings, Screen turns it off.
- Done when: two overlapping events for the same person show the mark, and the same times for two different people don't.

- **Bug fixes from the Dec 21 review (done):** repeating events and time zones, damaged or replaced data files, backups, email checks, a test run before each install with a way back, startup without the sample family, other websites kept out, the build's channel stamped by make_release.py. Tests for all of it are in `tests/` (`python3 -m unittest discover tests` and `node tests/test_browser.js`); run them before every release.
- **Settings saving fix (done, found Dec 22):** since 1.4, Save changes on the Home, People, Calendars, Filters, Email and Screen pages said Saved but dropped what was typed. Live got the fix with 1.4.2 on Dec 28.
- **New font (done, chosen by JC on Dec 25):** Figtree everywhere, instead of Space Grotesk and Inter from Google. It is written into css/fonts.css, with its license, because the updaters in 1.4 and 1.4.1 only copy .js and .css files; Live tablets go from 1.4 straight to a later build.
- **What's new popup fix (done):** each build carries its patch notes in js/notes.js, so the popup shows once after any install.
- **Simplifications from the Dec 21 review (done):** one What's new system instead of two; the sample data moved from js/data.js to js/demo.js, which loads only on the sample page (a new call in js/data.js needs a sample answer there); the QR code library loads with the first problem report; unused code removed; make_release.py puts only the files in its FILES list in the zip, so a new kind of file or a new folder has to be added there.

Small updates approved by JC on Dec 20, 2026 (all done):
- **Undo for All off:** the toast after All off gets an Undo. Undo puts back exactly the lights that were on, at their brightness and color, using a snapshot taken just before All off.
  - Done when: All off, then Undo within the toast's time, restores every light as it was; lights that were already off stay off.
- **Last checked time:** Settings, Updates and backups shows when the dashboard last checked GitHub and what it found ("Checked 9:41 PM, you're up to date", "Checked 9:41 PM, 1.4.3 is ready", "Checked 9:41 PM, couldn't reach GitHub").
  - Done when: the line updates after Check again and after the daily check.
- **Low sensor batteries:** a Hue sensor or switch at 15% battery or less shows in the health light ("Garage sensor battery is low (12%)", hint "Replace its battery soon."). It clears once the battery reads above 15%.
  - Done when: a sensor reporting 12% lights the health dot after a minute, and one at 80% doesn't.
- **Version on the clock:** holding the clock opens its card sheet as before, now with a line at the top showing the version, the update channel (Live or Dev), when the last update was installed and when it last checked.
  - Done when: the line shows correct values on a Dev and a Live build.
- **Updater file list:** make_release.py lists every file of the build in the manifest and in a files list inside the zip. The updater copies exactly the listed files (any folder inside the app folder; no absolute paths, no "..", never config.json or other data files), and falls back to today's rule when a build has no list.
  - Done when: a test build that adds a file in a new folder (for example lib/test.py) installs it through Install update, and data files are untouched.
- **Settings export and import:** Settings, Updates and backups gets Export settings (downloads one file with settings, people, calendars, filters, widgets, card colors, the Family calendar and on-screen changes) and Import settings (checks the file, makes a backup first, then restarts). Tablet only. The export holds private calendar links and the email app password, so the screen says to keep the file private.
  - Done when: an export from one copy imported into a fresh install shows the same calendars, people, widgets and Family events.
- **Log viewer:** Settings, System shows the dashboard's recent log (the last 200 lines, newest last) with a Refresh button. Tablet only. Passwords never appear in it.
  - Done when: the lines show and Refresh brings in new ones.

### 1.4.3: Safety and fixes
Approved by JC on Dec 28, 2026, from the Dec 28 review. No new features. The full list is in CHANGELOG.md.
- **Privacy and security:** only the dashboard's own device can open it unless Settings allows others; the phones' calendar link has a key; mail connections and senders are checked; updates need https, a checksum and the right version, and never install from Downloads overnight; other websites are kept out; flight feeds and the forecast get a rounded place; private events show as Busy.
- **Reliability:** a calendar never empties itself when its link answers with something else; invites are matched by their ID; people, calendars and filters have permanent ids, so renames keep everything; emails are never added twice or lost; one settings change at a time; repeating events are read much faster.
- **Screen:** a fuller month view, pop-ups in front of full screen cards, clear messages when a save fails, narrow and upright screens.
- **One test command:** `python3 tests/run_all.py`.
- Done when: every check passes, and updates from 1.4, 1.4.1 and 1.4.2 keep every setting.
- **For the phone page (3.1):** other devices are kept out in one place (`kept_out` in server.py). The phone page has to go through its PIN there, for every address and method.

## v3.0 (Sun Feb 7, 2027), built up over three Sundays

Decided and approved by JC on Dec 20, 2026. The light systems picked: Philips Hue (already in), LIFX, TP-Link Kasa / Tapo, Home Assistant. Details of build your own widgets get JC's approval before 2.0.3 is built.

**Nothing a family has set up is ever lost.** Every one of these builds keeps the Hue Bridge connection, the chosen rooms, the widget layout and sizes, card colors and every other setting exactly as they are. Old settings are carried forward into any new format (the Hue widget becomes the Lights widget with Hue already connected and the same rooms showing), and a backup is made before anything changes.

### 2.0.1: Text size and evening dimming (moved from 1.4.3)
Built together with adding and removing widgets, because compact views and text size need the same work.
- **Text size:** a slider in Settings, Screen (smaller to larger) that scales the whole dashboard; layout stays tidy at every step.
- **Evening dimming:** instead of switching straight to night mode, the screen eases down over the hour before night mode starts. Settings, Screen has an on/off switch.
- Done when: the slider changes text size live on the tablet, and the screen dims smoothly from 9:30 PM to 10:30 PM with the default night hours.

### 2.0.2: Lights groundwork
- One light system layer on the server: any system answers the same questions (rooms, lights, sensors) and takes the same commands (on/off, brightness, white, color, scenes). Hue moves onto it with no change anyone can see.
- Settings, Lights asks "Which lights do you have?" with Philips Hue, LIFX, TP-Link Kasa / Tapo and Home Assistant. Hue is already ticked and connected for anyone who had it.
- LIFX over home Wi-Fi (no account), shown in the Lights card next to Hue.
- Done when: an existing Hue setup updates with nothing to redo (same rooms, same tiles, same layout), and a LIFX bulb on the network can be found, switched and colored.
- **Lights follow night mode:** Settings, Lights picks rooms or lights to dim (or turn off) when night mode starts and when the screen goes black, and optionally to turn back on at the morning end of night mode. Off unless set up.
  - Done when: with a room chosen, it dims at night mode start and turns off at the black screen, and nothing changes for rooms not chosen.

### 2.0.3: Build your own widgets
- A "New widget" choice in the widget picker: pick a type, give it a name, an emoji and a color, and it appears in the picker next to the built-in widgets, resizable like them.
- Types proposed (to confirm with JC before building): text card, countdown, clock for any city, events from one filter, a picture from a link (refreshed every few minutes), a number from a link, and a button that runs a light scene.
- Done when: a family can make, edit and delete their own widget on the tablet, and it survives a restart and an update.
- **Photo frame when idle:** after a set time untouched (Settings, Screen; off unless turned on), the dashboard shows photos full screen, changing every so often, with the time in a corner. Photos come from a folder on the tablet or from picture links, reusing the picture-from-link work. A tap goes straight back to the dashboard. Never during night mode.
  - Done when: with photos added, the frame starts after the idle time, a tap returns to the dashboard, and night mode wins over it.

### 3.0: Lights for every system, and polish
- The Hue widget becomes the Lights widget: rooms and lights from every system ticked in Settings, together in one card, with the same tiles, colors and controls as today.
- TP-Link Kasa / Tapo and Home Assistant join Hue and LIFX. Home Assistant also brings in any brand it controls, including HomeKit-only lights.
- Build your own widgets finished from what 2.0.3 shows, plus fixes and polish across the board.
- Done when: an existing Hue user updates to 3.0 with nothing to redo; each system can be added in Settings, Lights; and the Lights card controls lights from two systems side by side.
- To check while building: newer Tapo devices need a TP-Link sign-in and encryption the server can't do with Python alone. If so, Tapo comes through Home Assistant, or JC decides on an extra package.

## After 3.0: one feature per Sunday

Spread by JC on Dec 20, 2026. Each keeps every existing setting, like every other build.

### 3.1: Phone page
- Phones on the home Wi-Fi open the dashboard's address and see a phone-sized page behind a family PIN (set in Settings): the agenda, add or edit Family events, the family note and the meal plan. Settings and anything private stay tablet-only.
- The tablet and the Hue Bridge get fixed addresses in the router (a guide in the README; nothing to build).
- Done when: two phones add an event that shows on the tablet within a minute, a wrong PIN gets nothing, and Settings can't be reached from a phone.

### 3.2: Email confirmations + reply to correct an event
- After a forwarded email adds an event, the sender gets a short reply: what was added, when, and for whom.
- Replying to that confirmation fixes the event in plain words ("make it the 20th", "at 7 pm", "for Sam", "delete it").
- Done when: a forwarded invite gets a confirmation within five minutes, and a reply changing the date moves the event.

### 3.3: Chore chart widget
- People's weekly chores in a widget; tap to tick one off; it resets each week (or each day for daily chores). Set up chores and who does them on the tablet. Optional: a weekly tally.
- Done when: chores can be added and assigned, ticked off on the tablet, and reset on schedule.

**Birthdays and anniversaries, part of 3.3 (moved from 1.4.3):**
- A list in Settings (name, date, birthday or anniversary, year optional). Each shows on its day in the calendar with a cake or ring emoji, and the countdown widget can count down to the next one. Ages and years together show when a year was given ("Sam turns 30", "5 years").
- The morning briefing mentions today's birthdays and anniversaries.
- Saved with the other settings, so backups, export and updates keep it.
- Done when: an added birthday shows on its date every year, the countdown can target the next one, and the briefing names it that morning.

**Morning briefing (optional), part of 3.3 (moved from 1.4.3):**
- Off by default; a switch in Settings, Screen.
- When on: the first wake after night mode ends shows a full-screen card with a greeting, today's weather (high, low, rain chance), today's events, tonight's dinner and any weather alert. Tap Got it! or wait 2 minutes to close it. Shows once a day.
- Done when: with the switch on, the first tap after 6:30 AM shows the briefing once, and with it off nothing changes.

### 3.4: Second screen with its own layout
- A second display (another tablet, or the Pi) can show a different layout: its own widgets, sizes and colors, picked from the first screen's Settings or on the screen itself. Calendars, settings and data stay shared.
- Done when: two screens show different layouts from one dashboard, and changing one doesn't move the other.

### 3.5: Two-way editing of Google and iCloud events
- Events on connected Google and iCloud calendars can be changed or deleted from the tablet, not only the Family calendar. Needs a sign-in per service (Google sign-in; an Apple app-specific password for iCloud), stored on the tablet like the email password.
- Done when: an event edited on the tablet changes on a phone's calendar within a few minutes, for both Google and iCloud.

## v4.0 (Sun May 2, 2027): it thinks ahead

Decided by JC on Dec 20, 2026. Only these features: leave-by times, light scenes tied to events, say it or type it, person view, set up from your phone, a Settings PIN, accessibility, the server split into modules, and the tests in the repo. Every build keeps every existing setting.

### 3.5.1 and 3.5.2: Fixes only
- No new features. Fix every open GitHub issue from JC and anything found while testing the 3.x builds at home.
- Done when: no open issue from JC about a 3.x build is left, or each remaining one has a note on why it waits.

### 3.6: Split the server into modules
- **Server split into modules:** server.py becomes one small starting file plus one file per area (calendars, email, weather and flights, lights with one file per light system, updates and backups, the web handler). Nothing changes on screen. The updater file list (from 1.4.2) installs the new files.
- **Tablets still on 1.4 or 1.4.1:** their updater doesn't know the file list, so from the new build they get server.py and none of the new files. server.py must still start on its own, download the missing files, and restart.
- Done when: the tests pass before and after the split with identical results, and tablets on 1.4, 1.4.1 and the previous build each update to the split one with every setting intact.

### 3.7: Settings PIN + set up from your phone
- **Settings PIN:** optional; when set, Settings (and anything that changes setup) asks for it on the tablet. Forgetting it is recoverable from the tablet itself (instructions in the README).
- **Set up from your phone:** Settings shows a QR code; scanning it on a phone on the home Wi-Fi opens the setup pages there (calendars, email, lights), protected by a one-time code shown on the tablet. Private details stay on the home network.
- Done when: with a PIN set, Settings can't open without it; and a phone that scans the QR code can add a calendar that then shows on the tablet.

### 3.8: Leave-by times + person view
- **Leave-by times:** events with an address show "Leave by 5:40", using drive time with traffic from home, plus a reminder on the tablet when it's time (and on the phone page). Needs a free maps key in Settings; without one, nothing changes.
- **Person view:** tap a person's name or color to see just their day: their events, chores and leave-by times, with a big Back button.
- Done when: an event with an address shows a leave-by time that moves with traffic, and tapping a person shows only their things.

### 3.9: Light scenes tied to events (opt-in) + accessibility
- **Light scenes tied to events:** nothing happens unless the family sets it up. In Settings, Lights, pick a word or filter (for example "Movie night") and a scene, room or light setting; matching events run it at their start (and optionally put the lights back at their end). Timed routines (like "Bedtime at 9:30") work the same way. Home Assistant scenes and scripts can be picked too.
  - Done when: with a rule set, a matching event runs its scene at the start; with no rules, lights are never touched.
- **Accessibility:** a high-contrast option, larger touch targets option, and proper labels for screen readers on every button and card. Works with the text size slider.
  - Done when: with high contrast on, every card and button is readable, and a screen reader names every control.

### 4.0: Say it or type it, plus polish
- **Say it or type it:** a microphone and text box on the Add sheet: "Soccer every Tuesday at 6 for Sam" becomes a repeating event for Sam. Uses the tablet's speech-to-text where available, and the optional Claude setting (already used for messy emails) for the hard ones; simple ones work without it. Always shows the event for a tap to confirm before adding.
- Polish across 3.6 to 3.9, and fixes for JC's open issues.
- Done when: typed and spoken phrases for one-off and repeating events, with a person and a time, turn into the right events after confirmation.

## How builds move

Three branches: `next` (private staging repo, work in progress), `dev` (public, weekly test builds) and `live` (public, stable).

0. **Updates never remove a family's setup.** Light connections, chosen rooms, widgets and layout, colors and all other settings carry forward through every build; format changes migrate the old settings, after a backup.
1. **Work done in chat goes to `next`.** Each piece gets the next 1.4.x version, its CHANGELOG section and a row here marked "Ready on next" (or "In progress on next" if unfinished). Nothing from chat goes to `dev` or `live` directly.
2. **Every Sunday at midnight (Central) the scheduled task compares `next` with `dev`:**
   - `next` is ahead and Ready: test it and publish it to `dev` as is.
   - `next` is ahead but In progress: finish that row's item, test, and publish to `dev` and `next`.
   - Same version on both: build the next Planned item as the next 1.4.x, test, and publish to `dev` and `next`.
   The "1.5" on `dev` is a retired label and counts as older than 1.4.1.
3. **Live moves only with JC's approval.** JC approved the Live milestones listed under the table above; the Sunday run promotes those on their dates if no open issue from JC is about the build. Any other promotion needs JC's green light in a conversation.
4. **To report a problem:** JC opens an issue on the public repo with the version in the title, like "1.4.1: weather card is blank". The next Sunday build fixes those first. Anyone can post on a public repo, so the Sunday run reads only issues opened by JC's account; a report from someone else counts once JC opens his own issue about it.
5. **Tests:** every build runs `python3 tests/run_all.py` before it is published, and publishes nothing unless all of it passes.
6. Nothing beyond this list is built without JC's approval. When the list runs out, the Sunday run asks for the next list instead of building.

## Next roadmap: resizable widgets (the defining 2.0 feature)

Decided and approved by JC on Dec 19, 2026. Scheduled as 2.0 (steps 1 and 2) and 2.0.1 (step 3) in the table above.

**Step 1 (2.0), widget modules.** Give every widget the same self-contained shape: its drawing code, compact view, smallest size, settings, styles and Spanish text in one place, and one way for the layout to ask it to redraw at a new size. Resizing then works the same for every widget, and new widgets become one drop-in piece. Browser code only: the server stays one file, so tablets on Live 1.4 can still install it.
- Done when: all nine widgets use the shared shape, the dashboard looks and works exactly as before, and every existing test passes.

**Step 2 (also 2.0), resizing:** dragging sides and corners, with no overlap and no gaps. **Step 3 (2.0.1):** adding and removing widgets, compact views and Reset layout. Together:

- Press and drag any side or corner of any card, the calendar included, to resize it.
- Cards never overlap and never leave a gap: growing one shrinks its neighbours, and the layout always fills the screen, however it was resized.
- Widgets can be added and removed; the others grow or shrink to fill the space.
- A small card switches to a compact view (weather shows just the temperature and icon).
- Sizes are saved and survive restarts, with a Reset layout button to go back to the default.
- Done when: every card resizes from its edges and corners, adding or removing a widget refills the screen, and nothing overlaps or leaves a gap at any size.

## Not scheduled yet
- Card / transactions widget for a shared card (waiting on which bank, to pick SimpleFIN or card alert emails).
