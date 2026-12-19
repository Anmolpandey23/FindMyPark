# Location diagnosis — 18 December 2026

The user reported allowing both site and macOS location permissions. A real request in the current embedded browser returned permission denied. The browser Permissions API reported `denied`; the document geolocation policy reported `allowed`. The app's Permissions-Policy allows same-origin geolocation. No current device location was obtained, so a successful current-location search has not been verified.

The web page cannot override a host/browser/OS denial. Close and reopen the embedded browser view, or open http://127.0.0.1:3000/ directly in Safari or Chrome and allow the exact site's request. localhost and 127.0.0.1 are separate origins. Check macOS Location Services for the actual hosting application if necessary. No permissions were bypassed or changed by this revision.

Implemented: clear stale location errors on retry and permission changes; separate location errors from parking-fetch errors; show the browser's reported permission and page-policy state; prevent duplicate button requests; ignore obsolete request responses; retry timeout/unavailable high-accuracy requests using a genuine lower-accuracy browser fix; never retry denials automatically or substitute IP-derived coordinates. Navigation errors share the same diagnosis.

Eight frontend tests pass, including granted-versus-denied diagnosis and fallback request behavior. TypeScript, ESLint and production build pass. Real device location remains blocked by the embedded browser in the observed session.

Reference: https://developer.mozilla.org/en-US/docs/Web/API/Geolocation/getCurrentPosition
