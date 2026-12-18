# Dashboard and history acceptance

- Compare student, occupancy, available and maintenance room counts against synthetic fixtures. Compare payment buckets and date-filtered collected revenue with the API response.
- Exercise date filters and loading, empty and error states; student access to the management dashboard must be denied.
- Search version history by type and record ID, inspect a snapshot, then restore a previous version with confirmation and reason. Verify a new version appears and a stale update offers reload.
- Confirm payment events remain intact and restoring a paid invoice cannot change its status or settled amount.
- Reject a room restore that would place capacity below current occupancy, and reject transaction state rewinds that bypass the lifecycle workflow.
- Manager must be denied the audit page; Administrator can filter and inspect audit events.
- Run `tests/dashboard-history.html` from the frontend static server.
