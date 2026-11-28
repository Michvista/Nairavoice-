# NairaVoice web app

The same journeys as the Android app in a browser, for demos and for anyone
who cannot install the APK: hold to talk (or type), tactile PIN pad, Naira
Eye through the camera, Scam Guard, balance, airtime and helper approvals.

Built with SvelteKit (single page, static adapter) and Tailwind. Icons are
drawn for this app in `src/lib/icons/Icon.svelte`. The font is Atkinson
Hyperlegible, designed by the Braille Institute for low vision readers.

```sh
npm install
npm run dev      # http://localhost:5173, proxies /v1 to the API on :8000
npm test         # assistant, voter and words unit tests
npm run check    # type check
npm run build    # writes build/, which the backend serves at /
```

Differences from the phone app, all deliberate:

* Notes are read by the server model (`/v1/notes/identify`); the phone reads
  them offline.
* A browser cannot tell if earphones are in, so it asks once per session
  before saying amounts aloud.
* Bank alerts stay on the phone app, where SMS never leaves the device.
* With the mock speech provider the talk button opens a text box.

Keyboard: Space or Enter on the talk button starts and stops listening,
R repeats, E opens Naira Eye, Escape cancels.
