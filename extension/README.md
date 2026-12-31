# ApplyPilot Chrome Extension (MVP)

This unpacked Chrome extension reads the local ApplyPilot profile, scans the
current page after you click **Scan this page**, shows editable suggestions,
and writes selected values only after you click **Fill selected fields**. It
does not press Next or Submit.

## Install for local development

1. Start the ApplyPilot backend on `http://127.0.0.1:8000` and make sure the
   profile, experience, education, and skills data are available.
2. Open `chrome://extensions` in Chrome and turn on **Developer mode**.
3. Select **Load unpacked** and choose this `extension/` folder.
4. Open a normal job application page, click the ApplyPilot toolbar icon, then
   use **Scan this page** in the side panel.

The extension requests access to the current tab only after user interaction
and can connect to the local API at `127.0.0.1:8000`. It does not send profile
or form data to an external service.

## MVP limits

- Field matching is deterministic and label based. It leaves uncertain fields
  untouched and does not generate screening-question answers.
- This first pass fills profile basics and selected recent experience or
  education values. Repeating every history row and handling employer-specific
  widgets need further work.
- Resume file upload controls are not filled yet.
- Forms that block script injection or use inaccessible custom controls may
  need dedicated support.
- The extension reads profile data from the local backend, which currently has
  no authentication. Keep the backend bound to loopback and do not expose it to
  the network.
