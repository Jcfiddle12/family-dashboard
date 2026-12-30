# Roadmap: Dec 20, 2026 to Mar 24, 2027

Schedule approved by JC on Dec 30, 2026. **Dev builds come out twice a week, on Sundays and Wednesdays at midnight, and one Live build goes out each Wednesday at 8 PM (Central).** The new look comes first; 2.0 is on Jan 10, 3.0 on Jan 24 and 4.0 on Mar 7.

| Dev build | Date | Item | Status |
|---|---|---|---|
| 1.4.1 | Sun Dec 20 | Code cleanup, Report a problem, full screen widgets, Hue sensors + Health check light | On dev Dec 20, 2026 |
| 1.4.2 | Sun Dec 27 | Overlap warnings + 7 small updates (+ What's new popup fix) | On dev Dec 27, 2026 |
| 1.4.3 | Wed Dec 30 | Safety and fixes: privacy and security, calendar and email reliability, fuller month view, onyx night mode, one command for all tests | On dev Dec 30, 2026 (a one-time exception, published during the day) |
| 1.6 | Sun Jan 3 | Palettes for the whole app, and a color for each widget | Planned |
| 1.6.1 | Wed Jan 6 | The new look: tags, tickets and flap clocks | Planned |
| 2.0 | Sun Jan 10 | v2.0: Widget modules (nothing looks different yet) | Planned |
| 2.0.1 | Wed Jan 13 | Resize by dragging sides and corners, Reset layout | Planned |
| 2.0.2 | Sun Jan 17 | Add and remove widgets, compact views, text size, evening dimming | Planned |
| 2.0.3 | Wed Jan 20 | Split the server into parts, with Hue on the shared light layer | Planned |
| 3.0 | Sun Jan 24 | v3.0: one Lights widget for Hue, LIFX and Home Assistant | Planned |
| 3.0.1 | Wed Jan 27 | Fixes only (no new features) | Planned |
| 3.1 | Sun Jan 31 | Settings PIN, set up from your phone, signed Live builds | Planned |
| 3.2 | Wed Feb 3 | Phone page + shared shopping list | Planned |
| 3.3 | Sun Feb 7 | Build your own widgets + photo frame when idle | Planned |
| 3.4 | Wed Feb 10 | Birthdays and anniversaries, morning briefing (optional), metric units and 24-hour clock | Planned |
| 3.4.1 | Sun Feb 14 | Fixes only (no new features) | Planned |
| 3.5 | Wed Feb 17 | Chore chart widget with stars and routines | Planned |
| 3.6 | Sun Feb 21 | Email confirmations + reply to correct an event | Planned |
| 3.7 | Wed Feb 24 | Events from a photo or PDF of a flyer | Planned |
| 3.8 | Sun Feb 28 | Leave-by times + person view | Planned |
| 3.9 | Wed Mar 3 | Light scenes tied to events (opt-in), lights follow night mode, accessibility | Planned |
| 4.0 | Sun Mar 7 | v4.0: Say it or type it, plus polish | Planned |
| 4.0.1 | Wed Mar 10 | Fixes only (no new features) | Planned |

**Live now: 1.4.2**, published Dec 28, 2026 with JC's go-ahead in chat, because Live 1.4 had security holes and dropped Settings changes.

**Live builds** (approved by JC on Dec 30, 2026; they replace the milestones from Dec 28). Every Wednesday at 8 PM Central, Live gets the newest build that has been on Dev for at least 14 days, unless an open GitHub issue from JC is about that build or the Live build. If every Dev build is on time, that means:

| Wednesday, 8 PM | Goes to Live |
|---|---|
| Jan 6 | Nothing yet (no build has had 14 days) |
| Jan 13 | 1.4.3 |
| Jan 20 | 1.6.1 |
| Jan 27 | 2.0.1 |
| Feb 3 | 2.0.3 |
| Feb 10 | 3.0.1 |
| Feb 17 | 3.2 |
| Feb 24 | 3.4 (the first one JC signs, see 3.1) |
| Mar 3 | 3.5 |
| Mar 10 | 3.7 |
| Mar 17 | 3.9 |
| Mar 24 | 4.0.1 |

If a Dev build slips, Live follows the 14-day rule, not this table.

Each row's version is the one to use. Each Planned row is one build and includes everything listed in its section below, and nothing more. The order counts more than the dates: when a fix or a hard item takes a slot, everything after it moves back one.

**Nothing a family has set up is ever lost.** Every build keeps the Hue Bridge connection, the chosen rooms, the widget layout and sizes, card colors and every other setting exactly as they are. Old settings are carried forward into any new format, and a backup is made before anything changes.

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
- **Onyx night mode (asked for by JC on Dec 30):** night mode is neutral black, without the old blue tint, on the calendar, cards and buttons.
- **Privacy and security:** only the dashboard's own device can open it unless Settings allows others; the phones' calendar link has a key; mail connections and senders are checked; updates need https, a checksum and the right version, and never install from Downloads overnight; other websites are kept out; flight feeds and the forecast get a rounded place; private events show as Busy.
- **Reliability:** a calendar never empties itself when its link answers with something else; invites are matched by their ID; people, calendars and filters have permanent ids, so renames keep everything; emails are never added twice or lost; one settings change at a time; repeating events are read much faster.
- **Screen:** a fuller month view, pop-ups in front of full screen cards, clear messages when a save fails, narrow and upright screens.
- **One test command:** `python3 tests/run_all.py`.
- Done when: every check passes, and updates from 1.4, 1.4.1 and 1.4.2 keep every setting.
- **For the phone page (3.2):** other devices are kept out in one place (`kept_out` in server.py). The phone page has to go through its PIN there, for every address and method.

## The new look (Jan 3 and Jan 6, 2027)

Approved by JC on Dec 30, 2026, from a prototype he tried. The design files are on the `design` branch of the private staging repo, in `new-look/`: start with its README. They stay private; never copy them to `next`, `dev` or `live`.

### 1.6: Palettes for the whole app, and a color for each widget
- **A palette changes the whole app:** the background, the calendar, every widget, Settings, the Inbox, the Add sheet, the setup page and every pop-up. One tap in Settings, Screen, and it shows at once.
- **Palettes named after airports:** DFW, DAL, ATL, IAH, SEA, HNL, JFK, DEN, LAS, MSP, TPA and HVN, plus Jet age, Field, Lounge, Miami and Teal. Use the airport code only: no airline names, logos or slogans anywhere in the app, its files or its notes.
- **Classic** is today's colors. It stays on until someone picks another palette, so an update changes nothing by itself.
- Every palette has a day and a night version. Night keeps the onyx background, whatever the palette.
- **The color picker is for one widget:** hold a widget, and its sheet offers the palette's own colors first, then a general set, then any color on the wheel. "Use palette color" takes it off again. The color picker never changes anything but that widget.
- A widget keeps its own color when the palette changes. The palette screen shows "Clear 3 widget colors" when there are any. Card colors a family picked before stay as those widgets' own colors, Soft or Bold included.
- People keep their own colors; they only get lighter or darker where the text would be hard to read.
- Done when: every screen follows the palette in day and night; a test in `tests/run_all.py` finds no text under 4.5:1 (3:1 for large text) in any palette or widget color; existing card colors look right after updating from 1.4, 1.4.1, 1.4.2 and 1.4.3; and the choices survive a restart, a backup and an export.

### 1.6.1: The new look
- Today's widgets drawn as things from a trip: a flap clock, Up next as a luggage tag, weather as a round sticker, flights on a flap board, the countdown as a boarding pass, meals as an order slip, lights as key tags, the note as label tape. In the calendar, today is a solid block, and special events get a ticket, a sticker or a label.
- Same widgets, same three places, same taps, holds and swipes. Moving and resizing come with 2.0.1. The lists, chores and family widgets in the prototype get this look when they are built (3.2, 3.3 and 3.5).
- The Add sheet, day view, Inbox, Settings and pop-ups match.
- Fonts are written into css/fonts.css with their licenses, like Figtree. Nothing loads from Google.
- Torn edges and paper are drawn once, not filtered live, so the tablet stays quick. Flaps only turn when what they show changes.
- Done when: the screens match the pictures on the `design` branch in day and night, with DFW, DAL and HNL; nothing is cut off with a full month; Spanish fits everywhere; every existing test passes; and scrolling is as smooth as in 1.6.

## v2.0 (Sun Jan 10, 2027): resizable widgets, built up over three builds

The defining 2.0 feature, decided and approved by JC on Dec 19, 2026.

### 2.0: Widget modules
- Give every widget the same self-contained shape: its drawing code, compact view, smallest size, settings, styles and Spanish text in one place, and one way for the layout to ask it to redraw at a new size. Resizing then works the same for every widget, and new widgets become one drop-in piece. The calendar becomes part of the layout too, and each widget keeps its own color (1.6).
- One list of widgets instead of three (js/widgets.js, setup.html and server.py each have their own today).
- The server gets ready to save a size for each card and more than four widgets, and keeps layout details it doesn't know. Layouts saved before stay as they are.
- Screenshot tests that compare the dashboard before and after, in day and night and in three palettes, so "looks the same" is checked and not guessed.
- No resizing yet.
- Done when: all nine widgets use the shared shape, the dashboard looks and works exactly as before, and every existing test passes.

### 2.0.1: Resize by dragging, and Reset layout
- Press and drag any side or corner of any card, the calendar included, to resize it.
- Cards never overlap and never leave a gap: growing one shrinks its neighbours, and the layout always fills the screen, however it was resized.
- The prototype on the `design` branch shows the way it should feel: press the settings icon, then drag, swap or color a widget.
- Taps, holds, swipes and scrolling near an edge keep working. A drag only starts once the finger moves.
- Sizes are saved and survive restarts and updates, with a Reset layout button to go back to the default.
- Done when: every card resizes from its edges and corners, nothing overlaps or leaves a gap at any size, and Reset layout brings back the default.

### 2.0.2: Add and remove widgets, compact views, text size, evening dimming
- Widgets can be added and removed; the others grow or shrink to fill the space.
- A small card switches to a compact view (weather shows just the temperature and icon).
  - Done when: adding or removing a widget refills the screen, and no card's content is cut off at its smallest size.
- **Text size:** a slider in Settings, Screen (smaller to larger) that scales the whole dashboard; layout stays tidy at every step.
- **Evening dimming:** instead of switching straight to night mode, the screen eases down over the hour before night mode starts. Settings, Screen has an on/off switch.
- Done when: the slider changes text size live on the tablet, and the screen dims smoothly from 9:30 PM to 10:30 PM with the default night hours.
- Android's own brightness is used where Fully Kiosk allows it, because a darker page alone doesn't dim the backlight.

### 2.0.3: Split the server into parts
- server.py's code moves into one file per area in the repo (calendars, email, weather and flights, lights with one file per light system, updates and backups, the web handler). Nothing changes on screen.
- make_release.py packs those files back into a single server.py for the zip, so every updater can install it, 1.4 and 1.4.1 included. This was tried on Dec 28 with the real updaters from 1.4, 1.4.1 and 1.4.2, and it worked.
- Keep these texts readable in the packed server.py, because older updaters look for them: `APP_VERSION = "`, `BUILD_CHANNEL = "` and `def settle_update`.
- **One light system layer:** any light system answers the same questions (rooms, lights, sensors) and takes the same commands (on/off, brightness, white, color, scenes). Hue moves onto it with no change anyone can see.
- Done when: the tests pass before and after the split with identical results; tablets on 1.4, 1.4.1, 1.4.2 and the previous build each update to it with every setting intact; and an existing Hue setup has nothing to redo (same rooms, same tiles, same layout).

## v3.0 (Sun Jan 24, 2027): lights for every system

Decided by JC on Dec 20, 2026. The light systems picked: Philips Hue (already in), LIFX, Home Assistant, TP-Link Kasa / Tapo (through Home Assistant for now).

### 3.0: One Lights widget
- The Hue widget becomes the Lights widget: rooms and lights from every system ticked in Settings, together in one card, with the same tiles, colors and controls as today.
- Settings, Lights asks "Which lights do you have?" with Philips Hue, LIFX and Home Assistant. Hue is already ticked and connected for anyone who had it.
- LIFX over home Wi-Fi (no account).
- Home Assistant brings in any brand it controls, including Kasa, Tapo and HomeKit-only lights. The Settings PIN only comes with 3.1, so Settings suggests a separate Home Assistant user without admin rights for the dashboard.
- Done when: an existing Hue user updates to 3.0 with nothing to redo; each system can be added in Settings, Lights; a LIFX bulb on the network can be found, switched and colored; and the Lights card controls lights from two systems side by side.

### Fixes only: 3.0.1, 3.4.1 and 4.0.1
- No new features. Fix every open GitHub issue from JC and anything found while testing at home.
- Done when: no open issue from JC about those builds is left, or each remaining one has a note on why it waits.

## After 3.0

### 3.1: Settings PIN, set up from your phone, signed Live builds
- **Settings PIN:** optional; when set, Settings (and anything that changes setup) asks for it on the tablet. Forgetting it is recoverable from the tablet itself (instructions in the README).
- **Set up from your phone:** Settings shows a QR code; scanning it on a phone on the home Wi-Fi opens the setup pages there (calendars, email, lights), protected by a one-time code shown on the tablet. Private details stay on the home network.
- Done when: with a PIN set, Settings can't open without it; and a phone that scans the QR code can add a calendar that then shows on the tablet.
- The PIN is checked by the server, not only by the page, with a wait after several wrong tries. It also guards export, backups and anything else that shows passwords or private links.

**Signed Live builds, part of 3.1:**
- A Live build only installs if JC has signed it. The signature covers the channel, the version and the zip's checksum. Tablets check it with a public key inside the app, plus a spare one.
- The private key stays on JC's own PC. It is never on GitHub, in the staging repo or in a scheduled task. JC makes it together with Claude in a chat before Jan 31.
- If the public key isn't in the repo by Jan 31, build the rest of 3.1, leave signing for 3.4.1, and tell JC.
- Dev builds aren't signed, because they are published automatically. Settings says so next to the update channel.
- Tablets on Live start checking once they run a build that has this: 3.2 on Feb 17. The first build that needs JC's signature is 3.4 on Feb 24, and then every Live build does, once a week. JC can drop signing before Jan 31 if that is too much; then leave it out of 3.1. Before Feb 24 the Live run's instructions have to change: prepare the build, ask JC to sign it, and publish it only when it is signed.
- Done when: a tablet on Live refuses a build with a missing or wrong signature and says why, and installs a signed one.

### 3.2: Phone page + shared shopping list
- Phones on the home Wi-Fi open the dashboard's address and see a phone-sized page behind a family PIN (set in Settings): the agenda, add or edit Family events, the family note and the meal plan. Settings and anything private stay tablet-only.
- The tablet and the Hue Bridge get fixed addresses in the router (a guide in the README; nothing to build).
- Done when: two phones add an event that shows on the tablet within a minute, a wrong PIN gets nothing, and Settings can't be reached from a phone.
- **Shopping list:** a shared list on the tablet (a widget and a full screen card) and on the phone page. Add, tick off, undo, and clear what's ticked. Items from both places show up on the other within a few seconds.
  - Done when: an item added on a phone shows on the tablet, one ticked off on the tablet is ticked on the phone, and the list survives a restart and an update.

### 3.3: Build your own widgets + photo frame
JC approves the details of build your own widgets before this is built.
- A "New widget" choice in the widget picker: pick a type, give it a name, an emoji and a color, and it appears in the picker next to the built-in widgets, resizable like them.
- Types proposed (to confirm with JC before building): text card, countdown, clock for any city, events from one filter, a picture from a link (refreshed every few minutes), a number from a link, and a button that runs a light scene.
- Done when: a family can make, edit and delete their own widget on the tablet, and it survives a restart and an update.
- Pictures and numbers from a link: https only, with a size limit, and what comes back is only ever shown as a picture or plain text.
- **Photo frame when idle:** after a set time untouched (Settings, Screen; off unless turned on), the dashboard shows photos full screen, changing every so often, with the time in a corner. Photos come from a folder on the tablet or from picture links, reusing the picture-from-link work. A tap goes straight back to the dashboard. Never during night mode.
  - Done when: with photos added, the frame starts after the idle time, a tap returns to the dashboard, and night mode wins over it.

### 3.4: Birthdays, morning briefing, metric units and 24-hour clock
**Birthdays and anniversaries:**
- A list in Settings (name, date, birthday or anniversary, year optional). Each shows on its day in the calendar with a cake or ring emoji, and the countdown widget can count down to the next one. Ages and years together show when a year was given ("Sam turns 30", "5 years").
- The morning briefing mentions today's birthdays and anniversaries.
- Saved with the other settings, so backups, export and updates keep it.
- Done when: an added birthday shows on its date every year, the countdown can target the next one, and the briefing names it that morning.

**Morning briefing (optional):**
- Off by default; a switch in Settings, Screen.
- When on: the first wake after night mode ends shows a full-screen card with a greeting, today's weather (high, low, rain chance), today's events, tonight's dinner and any weather alert. Tap Got it! or wait 2 minutes to close it. Shows once a day.
- Done when: with the switch on, the first tap after 6:30 AM shows the briefing once, and with it off nothing changes.
- If the What's new popup is waiting too, it comes first and the briefing after it.

**Metric units and 24-hour clock:**
- Settings, Screen gets two choices: Fahrenheit and mph or Celsius and km/h, and a 12-hour or 24-hour clock. Everyone who has the dashboard today keeps what they have now.
- They count everywhere: weather, flights, calendar, forecasts, Spanish texts and dates read from emails (the family's own time zone too).
- Done when: with Celsius and 24-hour chosen, no Fahrenheit, mph or AM/PM is left on any screen.

### 3.5: Chore chart with stars and routines
- People's weekly chores in a widget; tap to tick one off; it resets each week (or each day for daily chores). Set up chores and who does them on the tablet. Optional: a weekly tally.
- Done when: chores can be added and assigned, ticked off on the tablet, and reset on schedule.
- **Stars (optional):** each chore can be worth stars. The widget shows everyone's total, and a grown-up can take stars off when a reward is given.
- **Routines (optional):** a short list of steps for a time of day, like "Before school", that a child ticks off one by one with big pictures.
- Done when: a finished chore adds its stars, and a routine shows at its time and starts fresh the next day.

### 3.6: Email confirmations + reply to correct an event
- After a forwarded email adds an event, the sender gets a short reply: what was added, when, and for whom.
- Replying to that confirmation fixes the event in plain words ("make it the 20th", "at 7 pm", "for Sam", "delete it").
- Done when: a forwarded invite gets a confirmation within five minutes, and a reply changing the date moves the event.
- Only replies from a sender the mail service confirms count (the check from 1.4.3). Anything else waits in the Inbox.

### 3.7: Events from a photo or PDF of a flyer
- Forward or send a photo or PDF of a school flyer to the dashboard's email address, or pick one on the phone page, and its events are read from it.
- Uses the optional Claude setting, and only when the family turns this on. Settings says plainly that the picture is sent to Anthropic to be read.
- What it finds waits in the Inbox to be confirmed before anything goes on the calendar.
- Done when: a photo of a flyer with two dates gives two events to confirm, and with the setting off no picture leaves the home.

## v4.0 (Sun Mar 7, 2027): it thinks ahead

Decided by JC on Dec 20, 2026.

### 3.8: Leave-by times + person view
- **Leave-by times:** events with an address show "Leave by 5:40", using drive time with traffic from home, plus a reminder on the tablet when it's time (and on the phone page). Needs a free maps key in Settings; without one, nothing changes.
- **Person view:** tap a person's name or color to see just their day: their events, chores and leave-by times, with a big Back button.
- Done when: an event with an address shows a leave-by time that moves with traffic, and tapping a person shows only their things.

### 3.9: Light scenes tied to events (opt-in), lights follow night mode, accessibility
- **Light scenes tied to events:** nothing happens unless the family sets it up. In Settings, Lights, pick a word or filter (for example "Movie night") and a scene, room or light setting; matching events run it at their start (and optionally put the lights back at their end). Timed routines (like "Bedtime at 9:30") work the same way. Home Assistant scenes and scripts can be picked too.
  - Done when: with a rule set, a matching event runs its scene at the start; with no rules, lights are never touched.
- **Accessibility:** a high-contrast option, larger touch targets option, and proper labels for screen readers on every button and card. Works with the text size slider.
  - Done when: with high contrast on, every card and button is readable, and a screen reader names every control.
- Events that came by email only run a scene once someone in the family has approved them.
- **Lights follow night mode:** Settings, Lights picks rooms or lights to dim (or turn off) when night mode starts and when the screen goes black, and optionally to turn back on at the morning end of night mode. Off unless set up.
  - Done when: with a room chosen, it dims at night mode start and turns off at the black screen, and nothing changes for rooms not chosen.

### 4.0: Say it or type it, plus polish
- **Say it or type it:** a microphone and text box on the Add sheet: "Soccer every Tuesday at 6 for Sam" becomes a repeating event for Sam. Uses the tablet's speech-to-text where available, and the optional Claude setting (already used for messy emails) for the hard ones; simple ones work without it. Always shows the event for a tap to confirm before adding.
- Polish across 3.5 to 3.9, and fixes for JC's open issues.
- Done when: typed and spoken phrases for one-off and repeating events, with a person and a time, turn into the right events after confirmation.

## How builds move

Three branches: `next` (private staging repo, work in progress), `dev` (public, test builds twice a week) and `live` (public, stable, once a week).

0. **Updates never remove a family's setup.** Light connections, chosen rooms, widgets and layout, colors and all other settings carry forward through every build; format changes migrate the old settings, after a backup.
1. **Work done in chat goes to `next`.** Each piece gets the version its row names (or the next free one), its CHANGELOG section and a row here marked "Ready on next" (or "In progress on next" if unfinished). Nothing from chat goes to `dev` or `live` directly.
2. **The Dev run: every Sunday and Wednesday at midnight (Central).** It only ever publishes to `dev` (and `next`), never to `live`. It compares `next` with `dev`:
   - First, open issues from JC (see 4): fix those before anything else.
   - `next` is ahead and Ready: test it and publish it to `dev` as is.
   - `next` is ahead but In progress: finish that row's item, test, and publish to `dev` and `next`.
   - Same version on both: build the next Planned item under the version its row names, test, and publish to `dev` and `next`.
   - An item that isn't finished and tested is not published. It stays on `next` as "In progress on next" for the next run.
   - The "1.5" on `dev` is a retired label and counts as older than 1.4.1.
3. **The Live run: every Wednesday at 8 PM (Central), its own scheduled task.** JC approved this weekly push on Dec 30, 2026. It only ever publishes to `live`, and builds nothing new:
   - Pick the newest build that was published to `dev` at least 14 days ago and is newer than the one on `live`. Count from the time the commit with that version's manifest.json reached `dev`. No such build: do nothing and say so.
   - Stop and tell JC if an open issue from him is about that build or the Live build, or if a later Dev build fixed something serious in it (lost data, a security hole, a dashboard that doesn't start).
   - Take that build's own files from the history of `dev`, not today's `dev`. Stamp them with `python3 make_release.py <folder> live`, run every test, and test the update from the build that is on `live` now.
   - Publish to `live`, then download the zip from GitHub and check it against its checksum. Tell JC what went out.
   - From Feb 24 on, a Live build also needs JC's signature (see 3.1).
   - Anything else on `live` needs JC's green light in a conversation.
4. **To report a problem:** JC opens an issue on the public repo with the version in the title, like "1.4.1: weather card is blank". The next Dev build fixes those first, and later items move back if needed. Anyone can post on a public repo, so both runs read only issues opened by JC's account; a report from someone else counts once JC opens his own issue about it. An issue that a published build already fixed doesn't hold anything up (issue 1 was fixed in 1.4.2).
5. **Tests:** every build runs `python3 tests/run_all.py` before it is published, and publishes nothing unless all of it passes.
6. Nothing beyond this list is built without JC's approval. When the list runs out, the Dev run asks for the next list instead of building.

## After 4.0 (no dates yet)

Moved here by JC on Dec 28, 2026. Each needs a date from JC before it is built.

### Two-way editing of Google and iCloud events
- Events on connected Google and iCloud calendars can be changed or deleted from the tablet, not only the Family calendar. Needs a sign-in per service (Google sign-in; an Apple app-specific password for iCloud), stored on the tablet like the email password.
- Done when: an event edited on the tablet changes on a phone's calendar within a few minutes, for both Google and iCloud.
- iCloud first: it works with an app-specific password. Google needs its own sign-in project for each family and at least two builds.

### Second screen with its own layout
- A second display (another tablet, or the Pi) can show a different layout: its own widgets, sizes and colors, picked from the first screen's Settings or on the screen itself. Calendars, settings and data stay shared.
- Done when: two screens show different layouts from one dashboard, and changing one doesn't move the other.

### Kasa and Tapo lights without Home Assistant
- Older Kasa devices can be controlled over home Wi-Fi directly. Tapo and newer Kasa devices need a TP-Link sign-in and encryption that Python can't do alone, so they would need an extra package, which JC decides on.

## Not scheduled yet
- Card / transactions widget for a shared card (waiting on which bank, to pick SimpleFIN or card alert emails).
- Exports that leave out passwords and keys unless a box is ticked (needs JC's approval).
- Weeks that start on Monday (needs JC's approval).
- From the Dec 28 review, needs JC's approval: editing a Family event's title, date and time; Undo after deleting an event; day view that opens at the current time; an initial on each event in month view.
