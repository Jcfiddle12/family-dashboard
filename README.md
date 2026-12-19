# Family Dashboard

A touchscreen family calendar and home display. Runs on an Android tablet (Termux and Fully Kiosk Browser), a Raspberry Pi, or a Windows PC.

Calendars from iCal links, a shared Family calendar, events by email, weather and alerts, nearby flights, meal plan, Philips Hue lights, world clocks, English and Spanish.

## Branches and updates

| Branch | Channel | What it is |
|---|---|---|
| `main` | Live | The stable version. Recommended. |
| `dev` | Dev | Test builds with the newest features. May have bugs. |

Each branch has a `manifest.json` pointing at its newest release zip. The dashboard checks its channel once a day (Settings, Updates and backups) and only ever installs the newest release on that channel. Every version stays on the [Releases](../../releases) page, named `Family-Dashboard-<version>.zip`.

Updates replace program files only. Settings, calendars, passwords and Family events stay on the device and are never part of this repository.

## Install

Download the newest zip from [Releases](../../releases/latest) and follow `README.txt` inside it.
