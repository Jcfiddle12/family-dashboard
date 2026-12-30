# Patch notes

Newest first. Live builds are on the `live` branch. Dev builds are on the `dev` branch until JC approves one for Live. Every zip is in the `builds` folder.

## 1.4.3 (Dev, Dec 30, 2026)
- A safety and fixes build. Everything you have set up is kept.
- The dashboard now only opens on its own device. If you also open it on a phone, laptop or second screen, turn that on once in Settings, Calendars: "Other devices on your Wi-Fi can open the dashboard".
- The Family calendar link for phones now has a private key in it. Settings, Calendars shows the new link. Phones that already follow the calendar keep working until you turn the old link off there.
- The month shows about twice as many events when it's busy, and no label is cut off. What doesn't fit is a small +N by the date; tap it to open the day. Card colors and Refresh moved to the end of the filter row.
- Private events on linked calendars show as Busy, also in the countdown. Turn it off in Settings, Screen.
- Emails are only read when your mail service confirms who sent them. The others wait in the Inbox. (Some mail services never say; with those, nothing changes.) Mail connections are checked too, and nobody else's emails are opened.
- Automatic replies to unknown senders are off for new setups. If you have them on, there are at most 10 a day.
- From now on, forwarding an updated invite changes the event instead of adding a second one, and a cancelled invite removes it. This works for invites forwarded after this update. An email is never added twice, or lost when saving fails.
- Dates in emails are read better: time zones, evenings past midnight, due dates and nicely designed emails.
- Calendars keep their events when a link answers with an error page or half a file, and the health light says so.
- Renaming a person, calendar or filter keeps their events, colors, hidden events and filters.
- Large calendars open much faster.
- Planes are only looked up while the Flights card is on the board and the screen is awake. Flight feeds and the forecast get a rounded location, not your exact address. Weather alerts still use a closer one, because storm warnings follow exact outlines.
- Updates are checked more strictly, and a zip in Downloads never installs by itself. If the storage fills up during an update, your version stays.
- Other websites open in the same browser can't reach the dashboard at all. The map for planes is part of the app now.
- Anything you open from a full screen card comes up in front of it.
- If something can't be saved, the dashboard says so and keeps what you typed.
- The Lights card says when it's checking or can't reach the bridge. It no longer asks you to connect a bridge you already have.
- Changing an event's start time moves its end time too. Events over several days show the day they end.
- A slow connection no longer puts another month's events on the month you're looking at.
- Smaller and upright screens fit. The health light pulses a few times, then stays still.
- Night mode is onyx black now: the calendar, cards and buttons lost their blue tint. Card colors you picked yourself stay as they are. The small calendar and clock icons in the Add form show up at night too.
- More of the dashboard is in Spanish.

## 1.4.2 (Live, Dec 28, 2026; Dev, Dec 27, 2026)
- Overlap warnings: when one person has two events at the same time, both get a small warning mark, and tapping one shows what it overlaps with. All-day, quiet and Everyone events don't count. Turn it off in Settings, Screen.
- Settings keeps everything you change. On the Home, People, Calendars, Filters, Email and Screen pages, Save changes used to say Saved without keeping what you had typed or switched. If something you changed there went missing, please set it once more. This fixes the report in issue 1 (settings gone after an update).
- Export and import settings: everything you have set up in one file, to move to another device or keep a copy. In Settings, Updates and backups, and on the first page of setup on a new device. Keep the file private; it holds your calendar links and the email app password.
- New font: the whole dashboard and Settings now use Figtree, a friendlier font that fits a little more of each event's name. It is part of the app, so it looks the same without internet and nothing is fetched from Google to draw the screen.
- Undo after All off puts back exactly the lights that were on, at the same brightness and color.
- Low battery: the health light says when a Hue sensor or switch is at 15% or less.
- Hold the clock to see the version, the update channel, when it was installed and when it last checked for updates.
- Settings, Updates and backups shows when the dashboard last checked for updates and what it found, and has a log of what it has been doing.
- Updates copy exactly the files each build lists, so later builds can bring new folders.
- The What's new popup now shows after every update, however it was installed: from Settings, overnight, or by hand from a zip. Each build carries its own patch notes. A brand-new tablet no longer gets it.
- Right after an update or restart, the dashboard and Settings wait for the program to answer. They used to show a sample family instead, which looked like your own people and events were gone.
- Your data is safer: a damaged file is replaced with your newest backup instead of starting empty, unzipping a new version over the app folder keeps your settings, and every update makes a backup first. The health light says when a backup was used.
- Updates are tried out before they are installed. If a new version still won't stay running, the dashboard goes back to the version before by itself and doesn't install that one overnight again.
- Three weeks of nightly backups are always kept. Failed overnight updates used to push them out.
- Repeating events stay at the right time all year, including events from Outlook calendars and from forwarded invites, and in the Family calendar on your phones. Some were an hour off after a clock change.
- Rules like "first weekday of the month" show on the right days, and one unreadable event no longer hides its whole calendar.
- Email checks no longer stop when a mail server doesn't answer or a dropped file can't be read, and failed checks no longer fill the inbox history.
- The screen opens right away when the internet is down.
- Other websites open in the same browser can't read or change the dashboard.
- Overnight and Downloads installs skip the retired 1.5 build.
- The dashboard loads less when it opens: the sample family and the code for problem reports only load when they're needed.
- The Settings gear matches the buttons next to it. It was dark blue and hard to see in night mode.

## 1.4.1 (Dev, Dec 20, 2026)
- Patch notes: when an update is waiting, Settings, Updates and backups shows what's new in it before you install.
- After an update installs, the dashboard shows a What's new popup with the patch notes. Tap Got it! to close it; it only shows once.
- A Dev build running with the channel set to Live no longer shows the update dot or switches back to Live on its own.
- Code cleanup: shared helpers, one place for what only the tablet may open (the email test endpoint is now tablet-only), unused code and styles removed, clean default settings, shorter README.
- Report a problem (Dev builds only): a bug button on the toolbar. Say what went wrong and the dashboard makes a QR code; scan it with your phone and a GitHub issue opens already filled in with the version and technical details. Names, links and email addresses are taken out first, and a copy stays on the tablet. Live builds don't show it.
- Full screen widgets: tap the background of any side card (not a button or row) and it fills the screen; the clock and countdown go big and centered. Tap the X, tap outside it, or leave it for 2 minutes to go back. The weather card still opens the full forecast.
- Lights: a Sensors section under Bulbs shows Hue motion sensors (motion, temperature, battery) and switches (last used, battery). Tap a motion sensor to turn it on or off, like in the Hue app; hold any sensor for details. Lights that aren't in a room now show too. When every light is off, the All off button becomes All on, which brings every light back at its last brightness and color.
- Sample data no longer points at any real area.
- With Install updates overnight on, the dashboard checks again when the 3 AM install window opens, so a build published around midnight installs the same night.
- Health check light: an amber dot on the toolbar when something has stopped working for more than a minute (a calendar, email, weather, flights, the Hue Bridge or the update check). Tap it to see what, since when and what to try. It goes away by itself once things work again. Bug reports include what it shows.

## 1.5 (retired)
- Published briefly as the start of the Dev channel. Its changes are in 1.4.1.

## 1.4
- Updates now come from GitHub. The dashboard checks once a day and puts an orange dot on the Settings gear when a new version is out.
- Update channel in Settings: Live (stable) or Dev (newest features). Dev also takes a Live build if it is newer.
- Switch to Live: moving from Dev back to Live reinstalls the stable version and keeps your data.
- Install updates overnight: optional, installs between 3 and 5 AM after a backup.
- Every download is checked against its checksum before it is installed.
- Offline fallback: Install update uses the highest version zip in Downloads.
- Black screen overnight: the screen goes fully black during night mode hours and wakes on a tap. The first tap only wakes it.
- Examples and demo data now use generic names and places.
- Android setup guide added to the README.

## 1.3
- Lights widget redesign: rooms are tiles. Tap to turn a room on or off, hold for brightness, white temperature, colors and scenes.
- Each tile shows the color of its lights. Rooms with mixed colors show all of them.
- Bulbs section below the rooms for controlling single bulbs, including color.
- Lights that are off or unreachable are greyed out but keep their spot.

## 1.2
- Calendars are saved on the device, so the dashboard keeps showing them when the internet or a calendar service is down.
- Weather is kept for up to 12 hours when offline.
- English and Spanish, picked in Settings, Screen.
- The program is split into smaller files, which makes updates safer.

## 1.1
- Undo after deleting or changing an event.
- Press and hold a day to add an event there.
- Jump to any date, and search all events.
- The calendar goes back to today after a few minutes untouched.
- Settings page replaces the setup wizard after the first run.
- Install updates from a zip in Downloads, right from Settings.
- Nightly backups, three weeks kept, with one-tap restore.
- The dashboard restarts itself if it ever stops.
- Quiet calendars (like holidays) show in a softer style.
- Trips and multi-day events show as bars across the month.
- Weather alerts from the National Weather Service.

## 1.0
- Touchscreen family calendar with month, week and day views, and swipe between them.
- Any number of iCal calendars, plus a shared Family calendar.
- Add events by forwarding emails to the dashboard's Gmail. Unknown senders are ignored.
- People with their own colors, and an Inbox to review emailed events.
- Calendars menu and your own filters (like Trips or School).
- Per-event colors and emoji, duplicate merging and hidden entries.
- Weather with details, and nearby flights with a map.
- Swappable widgets: clock, weather, flights, up next, countdown, note, meal plan, lights and world clocks.
- Any card's color can be changed on the spot, with a full color wheel.
- Follows the tablet's light or dark setting, with night mode overnight.
- Setup wizard and installers for Android, Raspberry Pi and Windows.
