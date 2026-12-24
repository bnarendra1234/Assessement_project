# AI Use Record

## How I used AI

I used an AI assistant to plan the design, draft the implementation and tests, and prepare the documentation. The supplied output was checked against the assessment requirements and converted into a runnable project.

## Prompts used

1. Design a Python course enrollment and waitlist system with capacity limits, FIFO waitlist management, prerequisite checks, duplicate prevention, and thread-safe operations.
2. Generate service code with clear status results for invalid, duplicate, and ineligible requests.
3. Create standard-library unittest coverage for capacity, duplicates, FIFO order, prerequisites, drops, and eligibility changes.
4. Create a design document covering architecture, concurrency, assumptions, limitations, and follow-up improvements.

## Checks performed

- Editor diagnostics checked the service implementation.
- The project includes standard-library unittest coverage for 15 scenarios.
- The demo is available through `python -m course_waitlist`.

## Limitations

The starter project was not supplied, so the implementation follows the brief's service fallback. The Python interpreter was not available in the current Windows shell, so runtime tests could not be executed here. The project remains ready to run in an environment with Python 3.10 or later.
