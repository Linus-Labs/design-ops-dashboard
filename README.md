# Design dashboard

The design team's own page, showing their Trello board live, behind a sign-in. Built 28 Dec 2026.

- Live: https://linus-labs.github.io/design-ops-dashboard/ (GitHub Pages, folder `docs`).
- `page-from-design-team.html`: the team's page, unchanged. `server.py` lists the small changes made to it (`CHANGES`).
- `gate.html`, `gate.js`: the sign-in (password, then phone code). `build.py` joins everything into `docs/index.html`. Never edit that file by hand: its script rule would stop it.
- `supabase/functions/board`: the only door to the cards. It checks the sign-in, reads Trello, stores nothing. List names and their meanings: `SETTINGS` in `logic.ts`.
- `server.py` with `settings.json` runs the same page on one Mac without a sign-in.
- Tests: `python3 test_server.py`, `deno test tests/`.

The page reads Trello every 30 seconds while it is in view.
No secrets here. Function secrets on Supabase project `design-ops-dashboard`: TRELLO_KEY, TRELLO_READ_TOKEN (read only), TRELLO_BOARD, LEAVE_OUT.
To move to another board: change TRELLO_BOARD. To add a person: make a login on that project; sign-up is closed.
