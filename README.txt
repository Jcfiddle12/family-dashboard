FAMILY DASHBOARD
================

A touchscreen family calendar with the time, weather and planes overhead.
It runs on your PC now and moves to a Raspberry Pi later without changes.

Files
  index.html           the dashboard screen (the layout)
  css/dashboard.css    how the screen looks
  js/                  what the screen does, in parts:
                         i18n.js (English and Spanish), core.js (clock, weather, flights),
                         calendar.js, calendar-tools.js (search, jump, swiping, alerts),
                         data.js (talking to server.py), inbox.js, details.js,
                         widgets.js, cards.js, wheel.js (color wheel), app.js (start up)
  setup.html           the setup wizard and the Settings page
  server.py            small helper that reads your calendars, your email inbox and flight data
  config.json          your settings (calendar links, email inbox, location)
  Start Dashboard.bat  double-click to run on Windows
  family_calendar.json created automatically; holds the Family calendar
  cache\               created automatically; saved copies of your calendars
  backups\             created automatically; nightly backups


1. FIRST RUN AND THE SETUP WIZARD
---------------------------------
The first time the dashboard opens, a setup wizard walks you through
everything: home location, people and colors, calendar links (with a Test
button), email forwarding (with a Test button) and night mode. You can
reopen it any time with the gear button on the dashboard.

The wizard only opens on the device running the dashboard, because it shows
private calendar links. Everything it saves goes into config.json.

On a Windows PC:
1. Install Python 3 from https://www.python.org/downloads/
   During install, tick "Add python.exe to PATH".
2. Double-click "Start Dashboard.bat". A browser tab opens at http://localhost:8765
   Leave the black window open while you use it.
3. Press F11 in the browser for full screen.

Just want to look around? Open index.html directly (double-click it). It shows
sample data with no setup.


2. CONNECT YOUR CALENDARS (as many as you like)
-----------------------------------------------
Each calendar in config.json gets its own color and its own button on the
screen. The dashboard opens on the whole month; tap any day to see that
day's events in full, and use the arrows to step day by day. Tap a button to hide or show that calendar. Add more entries by copying
one of the blocks inside "calendars" and changing the name, color and link.

Paste each calendar's private iCal link into its "ics" field:

  Google Calendar
    calendar.google.com > gear icon > Settings > click the calendar on the left
    > "Integrate calendar" > copy "Secret address in iCal format".
    Do this for each calendar you want (yours, shared ones, kids' schedules).

  Outlook / Microsoft 365
    outlook.com > Settings > Calendar > Shared calendars > Publish a calendar
    > pick the calendar, "Can view all details" > Publish > copy the ICS link.
    (Work accounts may have publishing turned off by IT.)

  iCloud
    Calendar app > the share icon next to a calendar > turn on "Public Calendar"
    > copy the link. Links starting with webcal:// work as-is.

Calendars are checked for changes every 3 minutes. Tap the circular-arrow
Refresh button on the dashboard to get changes right away. iCloud can take
a few minutes of its own to publish an edit made on your phone.
Keep these links private: anyone with one can read that calendar.


3. THE FAMILY CALENDAR
----------------------
"Family" is a separate calendar kept by the dashboard itself, in
family_calendar.json. It is not your personal Google calendar.

  - Tap "+ Add" on the screen to add an event to it.
  - Tap any Family event to see details or delete it.
  - Events that came from email show a NEW tag for two days.

Want it on your phones too? Set "host" to "0.0.0.0" in config.json, restart, and
subscribe to http://<this computer's IP>:8765/family.ics from your phone's
calendar app. That only works on your home Wi-Fi.


4. WHO EACH EVENT IS FOR (Alex, SAM, EVERYONE)
-------------------------------------------------
Events are colored by person, not by calendar: Alex's are blue, Sam's are
pink, and Family events for Everyone stay green. Set the names, colors and
email addresses under "people" in config.json.

  - Forwarded emails go to whoever forwarded them. An email from Sam's
    address is filed for Sam; one from yours is filed for you.
  - To file it for someone else, put a tag in the subject when you forward:
      Fwd: [Sam] Dentist reminder      (for Sam)
      Fwd: Party [Everyone]               (for the whole family)
    @Sam or #Sam work too, in the subject or on the first line you type
    above the forwarded email. [Both], [Family] and [All] mean Everyone.
  - Personal calendars belong to someone with "person": "Alex" or "Sam".
  - On the screen: pick "For" when adding an event, and tap a Family event to
    change who it's for.

Everyone listed under "people" is allowed to forward emails. "allowed_senders"
is only for extra addresses that aren't a person, such as a shared inbox.


THE INBOX (top right of the calendar)
-------------------------------------
A red number on the Inbox button means an email needs a decision:
  - "Who is it for?"  The email had no [Name] tag, so the dashboard guessed
    (whoever forwarded it, or Everyone). Tap the right person, or Keep.
  - "No date found"  Nothing was added. Tap "Add it myself" to open the Add
    form with the title filled in, or Dismiss.
Emails with a [Name] tag skip the Inbox. Emails from senders who aren't on
the list never show up at all.

People & senders (second tab of the Inbox):
  - Add a person: type a name, tap Add person. Pick their color.
  - Add or remove each person's email addresses. Those addresses can forward
    events, and untagged events from them are filed for that person.
  - Other allowed senders: addresses that can send events but aren't a person,
    like a shared family inbox or a school. Their events go to Everyone.
  - Removing a person keeps their past events.
These changes are saved right away, on the dashboard device only.

Unknown senders: their email is ignored, and they get one automatic reply a
day saying it wasn't added. Newsletters, no-reply addresses and other
automatic emails never get a reply. Turn this off in Settings (gear), Email
forwarding step.


5. FORWARD EMAILS TO THE FAMILY CALENDAR
----------------------------------------
Set up a separate Gmail address just for the dashboard, then forward any
invite, reservation or school email to it. Within about two minutes the event
appears on the Family calendar.

Setup:
  1. Create a new Gmail account, for example yourlastname.dashboard@gmail.com
  2. In that account turn on 2-Step Verification:
     myaccount.google.com > Security > 2-Step Verification
  3. Make an app password: myaccount.google.com/apppasswords
     Name it "Family Dashboard" and copy the 16-letter password.
  4. In config.json, under "email_inbox":
       "enabled": true,
       "username": the new Gmail address,
       "app_password": the 16-letter password,
       and make sure each person's email address is listed under "people".
       Emails from anyone else are ignored.
  5. Restart the dashboard (close the black window, double-click the .bat again).

What it understands:
  - Calendar invites (.ics attachments): read exactly, including repeating events.
  - Plain emails: it finds the date, time and place in text like
      "Saturday, December 19th from 6-10pm"     "12/22 at 10:15am"
      "Date: Friday, January 8, 2027  Time: 7:30 PM  Location: ..."
      "Jan 15-17" (becomes an all-day trip)     "next Tuesday at 6"   "tomorrow at noon"
    The title comes from the email subject (Fwd: and Re: are removed), or a
    "What:" / "Event:" line if the email has one.
  - If it can't find a date, nothing is added and a notice appears on the
    screen with the email's subject, so you can add it by hand.

Optional, smarter reading with Claude:
  For messy emails (long newsletters, several events in one email), set
  "use_claude": true and paste an Anthropic API key from console.anthropic.com
  into "anthropic_api_key". Each email costs a fraction of a cent. If Claude is
  unreachable it falls back to the built-in reader.

Test without email:
  Save an email as a .eml file (Gmail: three dots > "Download message";
  Outlook: drag the email into a folder) and drop it into the inbox_drop folder.
  A .txt file also works: first line is the subject, the rest is the body.


6. FLIGHTS
----------
By default flights come from free services (airplanes.live, then adsb.lol,
then adsb.fi if the first is busy or blocked), and routes such as
DFW > ORD come from adsbdb.com (free). Nothing to set up.

When you get a USB ADS-B receiver running readsb or dump1090 on the Pi, set:
  "source": "local"
  "local_url": the receiver's aircraft.json address,
               usually http://localhost:8080/data/aircraft.json
The radius is "radius_miles".


7. NIGHT MODE
-------------
Between "start" and "end" under "night_dim", the screen switches to dark and
dims after a minute without a touch. The Auto / Light / Dark button on the
screen overrides it. After 3 minutes without a touch, the screen returns to
this month.


8. MOVING TO THE RASPBERRY PI
-----------------------------
1. Copy this whole folder to the Pi (USB stick, or scp from PowerShell).
2. On the Pi, open Terminal in the folder and run:   bash install-pi.sh
   It copies the dashboard to ~/family-dashboard, starts it at every boot,
   and opens it full screen when the desktop loads.
3. In Raspberry Pi Configuration: turn on auto login, turn off Screen
   Blanking, and turn on the on-screen keyboard if your version has it.
4. Reboot. To update later, copy the new folder over and run the installer
   again. Your config.json and Family calendar are kept.


9. ANDROID TABLET (GALAXY TAB A11+ OR SIMILAR)
-----------------------------------------------
Everything runs on the tablet itself. You need three free apps:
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
5. Settings > Apps > Termux > Battery > Unrestricted. Same for Termux:Boot.
6. In Fully Kiosk Browser set the Start URL to http://localhost:8765 and
   open it. The setup wizard takes it from there.

Restart it:        sh ~/family-dashboard/start.sh
See the log:       tail -f ~/family-dashboard/server.log
Update later:      Settings, Updates and backups (see UPDATES below).


TOUCH CONTROLS AND EXTRAS
-------------------------
Calendars menu The "Calendars" button at the top opens a menu to show or hide
               each calendar. "Show all" turns them all back on.
Your filters   The buttons next to it (Trips, School...) are your own filters,
               made in the setup wizard, Filters step. Tap an event on the
               tablet and pick its filters; tap a filter button to see only
               those events (tap more than one to combine, All to reset).
               A filter's color and icon are used for its events unless you
               gave the event its own. You can also pick filters when you Add.
Card colors    Tap the paint button in the toolbar, then tap any card (clock,
               weather, flights, calendar) to pick its background color, Soft
               or Bold. Or press and hold a card for a second. Default resets.
Any color      Every color row (events, cards, and people, calendars and
               filters in the wizard) ends with a rainbow button. It opens a
               color wheel: drag to pick, slide for brightness, or type a
               color code, then "Use this color".
Light or dark  The screen follows the tablet's own light or dark setting
               (Android Settings, Display). Night mode in the wizard still
               darkens and dims it overnight.
Swipe          Swipe the calendar left or right to go to the next or previous
               month (or day, in day view). The arrow buttons still work too.
Your own look  Tap any event, then pick a color and an emoji under "Color on
               this screen". The small dot keeps the calendar's own color so
               you can still tell where it came from. For repeating events,
               tick "Apply to every repeat". These changes only live on the
               dashboard (overrides.json); your real calendars are untouched.
Hide an entry  In the same place, "Hide this entry" (tap twice). Bring it back
               from Inbox, Hidden entries.
Duplicates     An event that is on more than one calendar (same title and
               time, or same invite) shows once, with one dot per calendar.
               Turn this off in the setup wizard, Screen step.
Flights        The list shows the nearest 10 planes; scroll it up and down.
               Tap a plane for its live route map, altitude, speed, heading,
               distance to its destination and a photo when one exists.
               The map loads from the internet (OpenStreetMap).
Weather        Scroll the hourly strip left and right for the next 24 hours.
               Tap the weather card for the 7-day forecast, sunrise, sunset,
               humidity, UV and wind gusts.


SWAP WIDGETS
------------
Press and hold any card on the left (or tap the paint button, then a card)
and pick what that spot shows: Clock, Weather, Flights, Up next, Countdown,
Family note, Meal plan, Lights or World clock. Picking one that's already on
screen swaps the two. The same screen sets the card's color and, for some
widgets, their settings (countdown date or filter, world clock cities,
Hue rooms). Saved in board.json.
Countdown      Count down to a date, or to the next event in a filter (Trips).
               Or tap any event and choose "Count down to this".


MEAL PLAN
---------
The Meal plan widget shows dinner for tonight and the next six nights. Tap a
night to type a dinner, pick an icon, or reuse a recent one. Tonight's dinner
also shows at the top of the calendar's day view.


PHILIPS HUE LIGHTS
------------------
No Hue account sign-in and no Hue app on the tablet. The dashboard talks
straight to your Hue Bridge (the small white box plugged into your router)
over your home Wi-Fi, the same way the Hue app does when you're home.
To connect: hold the Lights card (or Settings, Lights), press the round
button on top of the bridge, then tap Connect within 30 seconds. Pressing
the button is how the bridge knows you're allowed in; it gives the dashboard
its own key, saved in config.json. If the bridge isn't found on its own,
type its address (Hue app on your phone, Settings, Bridges, tap the bridge).
Keep using the Hue app on your phone to set up rooms and scenes; the
dashboard picks them up. It only works on your home network, not from
outside the house.
On the card: rooms sit at the top as tiles filled with the color their
lights are showing. Tap a tile to turn the room on or off; press and hold it
for brightness, white (warm to cool), color and the room's scenes. Scroll
down to Bulbs to do the same for each light on its own. Color bulbs get the
full color choice, white bulbs get warm to cool, plain bulbs just dim. A
tile that's off (or a bulb that's switched off at the wall) turns grey but
keeps its place. "All off" turns off every light.
Tip: give the bridge and the tablet fixed addresses in your router.


SETTINGS
--------
After the first-time setup, the gear button opens Settings instead of the
wizard. Tabs: Home, People, Calendars, Filters, Widgets, Lights, Email,
Screen, and Updates and backups. Change anything and tap Save changes; the
dashboard picks it up right away. Settings only opens on the tablet itself.


EVERYDAY SHORTCUTS
------------------
Undo           Hiding an entry, changing a color or emoji, swapping a widget,
               saving a note or dinner, and adding an event all show an Undo
               button for a few seconds.
Hold to add    Press and hold any day in month view to add an event that day.
Jump           Tap the month name at the top to pick any month, or a date.
Search         The magnifying glass searches two months back and a year ahead.
Snap back      After a few minutes untouched, the screen closes any open
               panels and returns to this month (Settings, Screen, to change
               how long or turn it off).


CALENDAR DISPLAY
----------------
Quiet calendars  Mark a calendar as quiet in Settings, Calendars (good for
                 holidays). Its events show lighter and only fill spare room,
                 so they never push other events into "+ more".
Travel days      Events that last more than one full day (trips, vacations)
                 show as one bar across the days instead of a chip on each.
Weather alerts   National Weather Service warnings and advisories for your
                 area show as a bar above the calendar. Tap for details, or x
                 to dismiss. Red means severe. Turn off in Settings, Screen.


UPDATES, BACKUPS AND RESTARTING
-------------------------------
Updates   New versions are published at
          https://github.com/Jcfiddle12/family-dashboard (live and dev branches)
          The dashboard checks there once a day. When a newer version is out,
          an orange dot shows on the Settings gear. Open Settings, Updates
          and backups, and tap Install update. Turn on "Install updates
          overnight" to have it install itself between 3 and 5 AM instead.
          Two channels, picked under Update channel:
            Live  the stable version (live branch). Recommended.
            Dev   test builds with the newest features (dev branch).
                  Dev also takes a Live release if it is newer.
          Switching from Dev back to Live offers "Switch to Live", which
          installs the stable version again. Your data is kept.
          The updater only ever installs the newest release on a channel. Older versions
          stay in the builds folder (each zip has its version in the name)
          if you ever want one by hand.
          Before installing, the dashboard checks the download's checksum,
          backs up your data and the old code, then restarts itself. Your
          settings, calendars, passwords and Family events never leave the
          tablet and are never replaced by an update.
          Offline? Download a zip on the tablet and tap Install update; the
          highest version in Downloads is used.
Backups   Every night after 3 AM your settings, Family calendar, widgets and
          on-screen changes are saved to the backups folder. Three weeks are
          kept. Back up now and Restore are on the same screen. Restoring
          saves a copy of the current state first.
Restart   The dashboard starts itself again if it ever stops. If the page
          loses the connection it shows "Reconnecting" and reloads on its own
          when the dashboard is back. Settings also has a Restart now button.


LANGUAGE
--------
Settings, Screen, Language: English or Español. Every button, label, date,
time and weekday switches, on the dashboard and in Settings. Things you type
(event names, notes, dinners, filter names) stay exactly as written, and
weather alerts stay in the language the Weather Service sends.


WORKING OFFLINE
---------------
Every calendar is saved on the tablet each time it downloads. When the
dashboard starts it shows the saved copies right away, then fetches fresh
ones in the background. If the internet drops, the saved copies keep showing
and the bottom corner says "Offline, showing calendars saved at ...". The
last weather forecast is kept for 12 hours the same way.


NIGHT MODE AND SLEEPING
-----------------------
Settings, Screen, Night mode darkens and dims the screen between the times
you pick (10:30 PM to 6:30 AM by default). Turn on "Black screen overnight"
and, after a minute untouched during those hours, the screen goes fully
black. Tap anywhere to wake it; that first tap only wakes the screen. It
goes black again after another minute untouched.
If Fully Kiosk's JavaScript interface is on (a Fully PLUS feature: Settings,
Advanced Web Settings, Enable JavaScript Interface), the backlight is also
turned all the way down while black.
To switch the screen truly off overnight instead, use Fully Kiosk's own
schedule (PLUS): Settings, Power Settings, Schedule Wakeup and Sleep, and
turn on Prevent from Sleep while Screen Off so the dashboard keeps updating.


PRIVACY
-------
config.json holds your private calendar links and the email app password.
Don't share it or post it online. The dashboard only listens on this computer
unless you change "host". The browser can't download config.json or
family_calendar.json from it.
