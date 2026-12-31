# ApplyPilot Chrome Extension (MVP)

The side panel uses the ApplyPilot workspace design and gives the saved
profile, form scan, field review, fill action, and answer memory one compact
application workflow. After pulling an update, open `chrome://extensions` and
click the reload icon on the ApplyPilot card to refresh the unpacked extension.

This unpacked Chrome extension reads the local ApplyPilot profile, scans the
current page after you click **Scan this page**, shows editable suggestions,
and writes selected values only after you click **Fill selected fields**. It
does not press Next or Submit.

When a field has no profile match, the extension shows required and
question-style fields so you can enter an answer. **Remember this answer next
time** is checked by default for new questions; uncheck it when you do not want
to save the answer. Matching questions are suggested on later forms. You can
edit a remembered answer in the side panel before filling it.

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
