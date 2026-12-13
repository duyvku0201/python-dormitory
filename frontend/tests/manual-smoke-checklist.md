# UI shell smoke checks

- Serve only `frontend` over HTTP; configure `api-base` in `index.html` and allow that frontend origin in the backend.
- With the API running, open the app with and without an authenticated session. Confirm the role and session state.
- Stop the API and reload. Confirm a visible connection error, not an empty or successful screen.
- Run `tests/api-client.html` from the static server and confirm it displays PASS.
- Check keyboard access, visible focus, skip link and narrow-screen layout.
- Verify protected API requests reject unauthorized users even if a UI action is hidden.
