# Manager operations acceptance

- Sign in with synthetic Manager and Administrator accounts. Search, create and edit student, zone, floor and room records; confirm masked identifiers in lists.
- Configure a period, fixed rates and a future electricity tariff. Confirm server validation is visible.
- Review a pending application, inspect the student's gender and preferred capacity, select an eligible room and approve with a deadline and reason.
- Exercise rejection with a reason when no eligible room exists. Confirm maintenance, full, deleted and gender-incompatible rooms never appear as eligible choices.
- Soft-delete and restore an eligible master record with confirmation and reason. Verify a stale version offers a reload and does not apply the change.
- Only Administrator sees role management; verify access enforcement directly against the API.
- Run `tests/manager-operations.html` from the frontend static server.
