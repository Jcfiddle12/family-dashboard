# Family Dashboard

A touchscreen family calendar and home display. Runs on an Android tablet (Termux and Fully Kiosk Browser), a Raspberry Pi, or a Windows PC.

Calendars from iCal links, a shared Family calendar, events by email, weather and alerts, nearby flights, meal plan, Philips Hue lights, world clocks, English and Spanish.

## Branches and updates

| Branch | Channel | What it is |
|---|---|---|
| `live` | Live | The stable version, updated on Wednesdays. Recommended. |
| `dev` | Dev | Test builds with the newest features, on Sundays and Wednesdays. May have bugs. |

Each branch has a `manifest.json` pointing at its newest zip. The dashboard checks its channel once a day (Settings, Updates and backups) and only ever installs the newest version on that channel. Every version stays in the [`builds`](builds) folder, named `Family-Dashboard-<version>.zip`, if you want an older one. What changed in each version is in [CHANGELOG.md](CHANGELOG.md), and the same notes show in Settings before you install an update.

Updates replace program files only. Settings, calendars, passwords and Family events stay on the device and are never part of this repository.

## Set up on an Android tablet

Everything runs on the tablet itself. No computer, account or subscription needed. Tested on a Galaxy Tab A11+; any Android 9 or newer tablet should work.

### 1. Install three free apps

- **Termux** and **Termux:Boot** from [F-Droid](https://f-droid.org). Use F-Droid, not the Play Store, because the Play Store version of Termux is out of date.
- **Fully Kiosk Browser** from the Play Store. Optional but recommended: it keeps the dashboard full screen, on, and handles the overnight screen schedule (PLUS license).

### 2. Download the dashboard

On the tablet, open the [stable builds folder](https://github.com/Jcfiddle12/family-dashboard/tree/live/builds), tap the highest `Family-Dashboard-<version>.zip`, then tap the download button. It saves to Downloads.

### 3. Install it with Termux

Open Termux and give it access to Downloads (tap **Allow** when asked):

```
termux-setup-storage
```

Then run this one line. It unzips the newest dashboard zip in Downloads and installs it:

```
pkg install -y unzip && unzip -o "$(ls -t ~/storage/downloads/Family*Dashboard*.zip | head -1)" -d ~ && bash ~/"Family Dashboard/install-android.sh"
```

### 4. Keep it running

1. Open **Termux:Boot** once, so the dashboard starts every time the tablet turns on.
2. In Android Settings, go to **Apps > Termux > Battery** and choose **Unrestricted**. Do the same for **Termux:Boot**. Without this, Android may stop the dashboard in the background.

### 5. Open it

In Fully Kiosk Browser, set the **Start URL** to:

```
http://localhost:8765
```

Or just open that address in Chrome on the tablet. The setup wizard walks you through your location, people, calendars, email and lights. Afterwards, the gear button on the dashboard opens Settings.

### Handy commands

Restart the dashboard:

```
sh ~/family-dashboard/start.sh
```

Watch the log:

```
tail -f ~/family-dashboard/server.log
```

### Updating

Nothing to do by hand. The dashboard checks GitHub once a day and puts an orange dot on the gear when a new version is out. Tap **Settings > Updates and backups > Install update**, or turn on **Install updates overnight**. To try test builds, set **Update channel** to Dev.

## Other devices

Raspberry Pi and Windows PC setup are in `README.txt` inside the zip.

## Working on it

Run every check (code, server, browser and Spanish texts) before a release:

```
python3 tests/run_all.py
```
