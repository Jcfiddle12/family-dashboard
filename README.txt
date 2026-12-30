FAMILY DASHBOARD
================

A touchscreen family calendar with the time, weather, planes overhead, meal
plan and lights. Runs on an Android tablet, a Raspberry Pi or a Windows PC.

Files
  index.html           the dashboard screen
  setup.html           first-time setup, then the Settings page
  css/, js/            how the screen looks and works
  server.py            reads your calendars, email, weather, flights and lights
  files.json           the list of the program's files, used by updates
  config.json          your settings (made by Settings; keep it private)
  install-android.sh   installer for an Android tablet
  install-pi.sh        installer for a Raspberry Pi
  Start Dashboard.bat  double-click to run on Windows
Created on their own: family_calendar.json (the Family calendar),
overrides.json (colors and hidden entries), board.json (widgets),
cache/ (saved calendars) and backups/ (nightly backups).


GETTING STARTED
---------------
Android tablet (Galaxy Tab A11+ or similar). You need three free apps:
  - Termux and Termux:Boot, from F-Droid (f-droid.org). Use F-Droid, not
    the Play Store; the Play Store version of Termux is out of date.
  - Fully Kiosk Browser, from the Play Store.
1. Download the newest "Family Dashboard" zip onto the tablet from
   https://github.com/Jcfiddle12/family-dashboard/tree/live/builds
   (it lands in Downloads).
2. Open Termux and run:   termux-setup-storage      (tap Allow)
3. Then run this one line:
   pkg install -y unzip && unzip -o "$(ls -t ~/storage/downloads/Family*Dashboard*.zip | head -1)" -d ~ && bash ~/"Family Dashboard/install-android.sh"
4. Open Termux:Boot once.
5. Android Settings > Apps > Termux > Battery > Unrestricted. Same for
   Termux:Boot.
6. In Fully Kiosk Browser set the Start URL to http://localhost:8765
Restart it:   sh ~/family-dashboard/start.sh
See the log:  tail -f ~/family-dashboard/server.log

Raspberry Pi: copy this folder to the Pi, open Terminal in it and run
bash install-pi.sh. It installs to ~/family-dashboard, starts at every boot
and opens full screen. In Raspberry Pi Configuration turn on auto login and
turn off Screen Blanking.

Windows PC: install Python 3 from python.org (tick "Add python.exe to
PATH"), then double-click Start Dashboard.bat. Press F11 for full screen.
Just looking around? Open index.html directly; it shows sample data.

The first time it opens, a setup page walks you through your location,
people, calendars, filters, widgets, lights, email and screen. After that
the gear button opens Settings with the same tabs. Settings only opens on
the dashboard device itself, because it shows private links.


CALENDARS
---------
Add as many as you like in Settings, Calendars, each with its own color and
an optional person it belongs to. Each needs its private iCal link:
  Google     calendar.google.com > gear > Settings > the calendar >
             Integrate calendar > Secret address in iCal format
  Outlook    outlook.com > Settings > Calendar > Shared calendars >
             Publish a calendar > Can view all details > copy the ICS link
             (work accounts may have publishing turned off)
  iCloud     Calendar app > share icon by the calendar > Public Calendar >
             copy the link (webcal:// links work as-is)
Keep these links private: anyone with one can read that calendar.
Calendars refresh every few minutes; the Refresh button (at the end of the
filter row) gets changes now. Events marked private show as Busy (Settings,
Screen to turn off).
Mark a calendar Quiet (good for holidays) and its events show lighter and
never push other events into the +N by the date.

The Family calendar is kept by the dashboard itself. Tap + Add to add to
it, and tap a Family event to change who it's for or delete it. To see it
on your phones, set "host" to "0.0.0.0" in config.json and restart. Settings,
Calendars then shows a link to subscribe to on each phone (home Wi-Fi only).
Keep it private: it holds a key. Other devices can't open the dashboard
itself unless you turn that on in the same place.


PEOPLE AND EMAIL
----------------
Events are colored by person. Add people and their email addresses in
Settings, People (or Inbox, People & senders).

Forward any invite, reservation or school email to the dashboard's own
Gmail address and it lands on the Family calendar within about two minutes.
Set it up in Settings, Email:
  1. Make a new Gmail account just for the dashboard.
  2. Turn on 2-Step Verification: myaccount.google.com > Security.
  3. Make an app password: myaccount.google.com/apppasswords
  4. Enter the address and the 16-letter password in Settings, Email.
Who it's for: the person who forwarded it, unless the subject has a tag
like [Sam], @Sam or #Sam. [Everyone], [Both], [Family] and [All] mean
everyone. Only people's addresses and "other allowed senders" are read,
and only when the mail service confirms the sender (Gmail always checks).
Everyone else is ignored and never read. An automatic reply can be turned on in Settings, Email (at
most 10 a day). Newsletters and no-reply senders never get one.
Forward an updated or cancelled invite and the event changes or goes away.
It reads calendar invites exactly, and finds dates in plain text such as
"Saturday, December 19th from 6-10pm", "12/22 at 10:15am", "Jan 15-17" or
"next Tuesday at 6". Optional: turn on Claude in Settings, Email for messy
emails (needs an Anthropic API key; a fraction of a cent per email).

The Inbox button shows a red number when an email needs a decision: who it
is for (no tag), no date found (tap Add it myself), or a sender the mail
service couldn't confirm.
Testing without email: drop a .eml file (or a .txt with the subject on the
first line) into the inbox_drop folder.


ON THE SCREEN
-------------
Calendars menu  Show or hide each calendar. Show all turns them back on.
Your filters    Made in Settings, Filters (Trips, School...). Tap a filter to
                see only those events; tap an event to set its filters.
Swipe           Left or right for the next or previous month or day.
Hold to add     Press and hold a day to add an event there.
Jump            Tap the month name to pick any month or date.
Search          The magnifying glass searches two months back and a year
                ahead.
Your own look   Tap an event to give it a color and emoji on this screen
                (and every repeat), or Hide this entry. Your real calendars
                are untouched. Hidden entries come back from the Inbox.
Undo            Most changes show an Undo button for a few seconds.
Duplicates      An event on more than one calendar shows once, with a dot
                per calendar (Settings, Screen to turn off).
Overlaps        Two timed events for one person at the same time get a small
                warning mark; tap one to see what it overlaps with (Settings,
                Screen to turn off).
Travel days     Events over more than one full day show as one bar.
Weather alerts  National Weather Service warnings show above the calendar.
Snap back       After a few minutes untouched, the screen returns to this
                month (Settings, Screen).
Full screen     Tap the background of a side card to fill the screen with
                it. Tap the X or outside it to go back; it also goes back
                by itself after 2 minutes.
Card colors     Tap the paint button (end of the filter row) then a card, or
                hold a card, to set its color. Every color row has a rainbow
                button for any color.
Light or dark   Follows the tablet's own setting.


WIDGETS
-------
Hold any card on the left to pick what that spot shows: Clock, Weather,
Flights, Up next, Countdown, Family note, Meal plan, Lights or World clock.
Picking one that's already showing swaps the two.
Weather    Scroll the hourly strip; tap for the 7-day forecast and details.
           Data from Open-Meteo.com.
Flights    The nearest 10 planes. Tap one for its route map, altitude,
           speed and a photo. Uses free public feeds (adsb.fi, adsb.lol,
           airplanes.live), only while the card is on the board and the
           screen is awake; nothing to set up.
           With your own ADS-B receiver, set "source": "local" and
           "local_url" under "flights" in config.json.
Countdown  To a date, or to the next event in a filter. Or tap any event
           and choose Count down to this.
Meal plan  Tonight and the next six nights. Tap a night to set dinner.
Lights     Philips Hue, see below.


PHILIPS HUE LIGHTS
------------------
No Hue account and no Hue app on the tablet. The dashboard talks straight
to your Hue Bridge over your home Wi-Fi. To connect: Settings, Lights (or
hold the Lights card), press the round button on the bridge, then tap
Connect within 30 seconds. Rooms and scenes come from the Hue app on your
phone.
Rooms are tiles filled with their lights' colors. Tap to turn a room on or
off; hold for brightness, white, color and scenes. Scroll down to Bulbs to
control each light. Off or unreachable lights turn grey but keep their spot.
Sensors: motion sensors show recent motion, temperature and battery; tap
one to turn it on or off (while off, its motion automations don't run).
Switches show when they were last used and their battery; change what
their buttons do in the Hue app. Hold any sensor for details.
All off shows an Undo for a few seconds, which puts back exactly the lights
that were on. When every light is off, All off becomes All on (each light
comes back at its last brightness and color).
Tip: give the bridge and the tablet fixed addresses in your router.


NIGHT MODE AND SLEEPING
-----------------------
Settings, Screen, Night mode darkens and dims the screen between the times
you pick (10:30 PM to 6:30 AM by default). Turn on Black screen overnight
and, after a minute untouched in those hours, the screen goes fully black.
The first tap only wakes it.
With Fully Kiosk's JavaScript interface on (PLUS: Settings, Advanced Web
Settings, Enable JavaScript Interface), the backlight also turns all the
way down. To switch the screen off completely, use Fully Kiosk's Schedule
Wakeup and Sleep (PLUS) with Prevent from Sleep while Screen Off turned on.


UPDATES, BACKUPS AND RESTARTING
-------------------------------
Updates   The dashboard checks GitHub once a day
          (https://github.com/Jcfiddle12/family-dashboard). When a newer
          version is out, an orange dot shows on the gear. Open Settings,
          Updates and backups to read what's new and tap Install update,
          or turn on Install updates overnight (3 to 5 AM, after a backup; it
          checks again at 3 AM, so new builds install that night).
          Dev builds come out on Sundays and Wednesdays at midnight, Live
          builds on Wednesday evenings.
          After an update, a popup shows what changed. Hold the clock to
          see the version, the channel, when it was installed and when it
          last checked.
          Update channel: Live (stable, the live branch) or Dev (test
          builds, the dev branch). Dev also takes a Live build if it is
          newer. Switch to Live goes back to the stable version.
          Every download is checked against its checksum and tried out
          before it is installed, which can take a minute. The old version
          and your data are backed up first. If the new version won't stay
          running, the old one comes back by itself. Your settings,
          calendars, passwords and Family events are never replaced by an
          update.
          Older versions are in the builds folder on GitHub. Offline? Put a
          zip in Downloads and tap Install update; the highest version is
          used. It never installs by itself, and Settings says whether it
          was checked against GitHub.
Backups   Every night after 3 AM your settings, Family calendar, widgets
          and on-screen changes are backed up; three weeks are kept. Back
          up now and Restore are in Settings, Updates and backups. If a
          file gets damaged, the newest backup is used by itself.
Export    Settings, Updates and backups, Export settings puts everything
          you have set up in one file in Downloads: settings, people,
          calendars, filters, widgets, card colors, the Family calendar and
          on-screen changes. On another device, copy the file to its
          Downloads folder and tap Import, on the first page of setup or in
          the same place in Settings. An import replaces what is on that
          device, after a backup. Keep the file private: it holds your
          calendar links and the email app password.
Health    An amber dot on the toolbar means something has stopped working
          for more than a minute: a calendar, email, weather, flights, the
          Hue Bridge or the update check, or that a Hue sensor's battery is
          low. Tap it to see what, since when and
          what to try. It goes away by itself once things work again.
Problems  On Dev builds a bug button sits on the toolbar. Say what went
          wrong and tap Make report; scan the QR code with your phone and a
          GitHub issue opens already filled in. Names, links and email
          addresses are taken out first, and a copy is kept on the tablet
          (bug_reports.json). Live builds don't have the button.
Log       Settings, Updates and backups shows what the dashboard has been
          doing since it last started, without passwords or private links.
Restart   The dashboard restarts itself if it ever stops, and the page
          reconnects on its own. Settings also has Restart now.


LANGUAGE AND OFFLINE
--------------------
Settings, Screen, Language: English or Español. Things you type stay as
written.
Calendars are saved on the device each time they download, so they keep
showing if the internet drops ("Offline, showing calendars saved at ...").
The last forecast is kept for 12 hours. The font (Figtree, SIL Open Font
License) is part of the app, in css/fonts.css, and so is the map for planes
(Leaflet, BSD license, in js/leaflet.js).


PRIVACY
-------
config.json holds your private calendar links and the email app password,
and so does a settings file you export. Don't share them. The dashboard only
opens on this device. With "host" changed, other devices get only the Family
calendar, with the key in its link, unless you turn on "Other devices on your
Wi-Fi can open the dashboard" in Settings, Calendars. A proxy on this device,
like tailscale serve, counts as another device. Settings opens only here,
unless config.json has "allow_remote_setup": true. Other websites can't read
or change anything. Flight feeds get your position rounded to about half a
mile. To open the dashboard by a name of your own, add it to config.json:
"allowed_hosts": ["dash.example.com"]  and turn on the same switch.
