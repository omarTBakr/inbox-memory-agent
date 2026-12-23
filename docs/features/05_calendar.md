# Google Calendar

## What it does
Offers only times you are free, and books the meeting when you approve the reply.

## How it works
`gcal.py` reads your busy times and keeps what fits your working hours, the buffer between meetings and your no-meeting rules.
If the sender names a time, the agent tries that one first.

A meeting is only *proposed* while the reply is written. On **Send** the time is checked again, the reply goes out, and then the
event is created and the sender invited. If the time was taken meanwhile, nothing is sent and you are told. A meeting is kept only
if the reply really names its time, so a holding reply never books one.

If the calendar is off or cannot be read, the agent offers no time and leaves the email to you.

## Settings
**Settings → Calendar**, and working hours, meeting length and buffer in **Profile**. The app asks Google for busy times and events
only, not full calendar access. It never reads the titles or guests of your events.

## Tests
`tests/test_calendar.py`, including time zones and a busy hour.

## Known limits
If you edit the time in the Gmail draft, the meeting is still booked at the suggested time.

## Diagram
![Google Calendar](../../software_engineering/6_sequence_diagram/uc21_book_meeting.png)
