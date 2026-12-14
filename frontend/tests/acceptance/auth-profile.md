# Auth and profile acceptance

- Register a synthetic student with all profile fields. Verify duplicate email, student code and CCCD are rejected and no incomplete account remains.
- Log out and log back in; refresh the page and verify the session and profile remain available.
- Edit phone and address. Verify other fields cannot be edited by a Student and a stale version produces a reload message.
- Submit invalid credentials and verify an accessible error. Check keyboard navigation and a narrow viewport.
- Verify API authorization directly; changing browser state must not grant a role. Do not log personal information.
- Run `tests/auth-profile.html` and `tests/api-client.html` from the frontend static server.
