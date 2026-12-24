# Course Waitlist

Enrollment, dropping, and FIFO waitlist promotion for one course offering. The implementation is a standard-library Python module with an in-memory store.

## Requirements

Python 3.10 or later. No third-party packages are needed. The code was tested with Python 3.13.

## Run the tests

From the project root:

```text
python3 -m unittest discover -s tests -v
```

## Run the demo

From the project root:

```text
python3 -m course_waitlist
```

## Use from code

```python
from course_waitlist import CourseOffering

course = CourseOffering("CS-201", capacity=30, prerequisites={"CS-101"})
course.register_learner("ana", {"CS-101"})
result = course.enroll("ana")
result = course.drop("ana")
```

## Project layout

- `course_waitlist/service.py`: service implementation
- `tests/test_service.py`: unit and concurrency tests
- `DESIGN.md`: design specification and tradeoffs
- `AI_USE_RECORD.md`: AI use record and verification evidence

## Assumptions

Eligibility means the learner has completed every prerequisite. An ineligible learner is rejected at enrollment. If a queued learner becomes ineligible, they are skipped during promotion and keep their place in line. See `DESIGN.md` for the full policy.

## Limitations

State is in memory and lost on restart. Locking works within one process only. There are no notifications or audit logs. See `DESIGN.md` for follow-up risks.
