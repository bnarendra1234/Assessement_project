# Design Specification: Course Enrollment and FIFO Waitlist

## Summary

This service handles enrollment, dropping, and FIFO waitlist promotion for one course offering. It is an in-memory Python module with no frontend, persistence layer, or external services.

## Service boundary

`CourseOffering` owns enrollment state, the waitlist queue, and learner eligibility data for one offering. Callers interact through:

- `register_learner(learner_id, completed_courses)`
- `enroll(learner_id)`
- `drop(learner_id)`
- `enrolled()`, `waitlist()`, `seats_available()`, `is_eligible()`

## Data model

| Field | Type | Purpose |
|---|---|---|
| `capacity` | int, at least 1 | Maximum enrolled learners |
| `_completed` | dict of learner to frozenset | Completed-course records |
| `_enrolled` | set of learner IDs | Seated learners |
| `_waitlist` | deque of learner IDs | Waiting learners in join order |

The enrollment set and waitlist are disjoint. The waitlist is ordered by join time.

## Results

Every request returns a `Result` with a `Status`, learner ID, message, and promoted learner tuple. Invalid and duplicate requests return statuses rather than raising exceptions. Setup errors raise `ValueError`.

- Eligible request with a free seat: `ENROLLED`
- Eligible request with a full course: `WAITLISTED`
- Already enrolled: `ALREADY_ENROLLED`
- Already queued: `ALREADY_WAITLISTED`
- Ineligible: `INELIGIBLE`
- Unknown or empty learner: `INVALID`
- Drop enrolled learner: `DROPPED` and automatic promotions
- Drop queued learner: `REMOVED_FROM_WAITLIST`
- Drop neither: `NOT_REGISTERED`

## Eligibility policy

A learner is eligible when completed courses include every prerequisite. Eligibility is checked at request time and at promotion time. An ineligible learner is rejected at enrollment and never joins the waitlist.

If a queued learner becomes ineligible, they are skipped during promotion and retain their place. They are promoted once eligible again because `register_learner` runs seat filling. Enrolled learners are not removed if eligibility later changes.

## Promotion rule

`_fill_seats()` runs after a drop of an enrolled learner or a learner-data update. It walks the queue from the front. Eligible learners take free seats in FIFO order. Ineligible learners and entries reached after capacity is full remain in relative queue order.

After every public operation, no eligible waitlisted learner exists while a seat is free. `check_invariants()` asserts this.

## Concurrency

A single reentrant lock (`threading.RLock`) protects every public operation. This makes the capacity check, seat assignment, and queue update atomic within one process. A multi-worker deployment needs shared transactional storage or database locking.

## Assumptions and tradeoffs

- Prerequisites are a simple all-required set.
- Eligibility uses completed course IDs only.
- Queue removal and skipping are O(n), which is suitable for a single offering.
- A learner who remains ineligible can hold a waitlist position indefinitely.
- State is in memory and lost on restart.
- There are no notifications or audit logs.

## Testing

The standard-library unittest suite covers capacity, duplicates, FIFO promotion, prerequisite failures, skip-and-retain behavior, invalid requests, repeated drops, concurrency, and invariant checks.
