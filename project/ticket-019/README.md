# Ticket 019: declared effects and outcomes for KVM routes

- **ID**: ticket-019
- **Status**: IN_PROGRESS
- **Source**: PLF-019 (R08) of cotutorial/cotutorial

CoTutorial imports `execute_uri`, which this connector did not have, and reads
only `isError`, which this connector never returns.

- [x] AC-01: A route is a declared read, a declared command or undeclared.
- [x] AC-02: A command needs `allow_command=True`; an undeclared route is refused.
- [x] AC-03: Success, `degraded-backend` and `precondition-unmet` are told apart.
- [x] AC-04: Tests use fakes; no event reaches a device.

This repository has no ticket allocator, so the number follows PLF-019 and the
worktree was created by hand.
