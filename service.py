"""Enrollment, drop, and FIFO waitlist promotion for one course offering.

All state lives in memory. Every public method runs under a single lock, so
each request is applied atomically with respect to other threads.

Policies:
  * Eligibility = the learner has completed every prerequisite of the offering.
  * An ineligible learner is rejected at enrollment and is never waitlisted.
  * During promotion, an ineligible learner reached in the queue is skipped and
    keeps their place in line. Promotion continues with the next eligible learner.
  * Enrolled learners are not removed if their eligibility later changes.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Iterable


class Status(str, Enum):
    ENROLLED = "enrolled"
    WAITLISTED = "waitlisted"
    ALREADY_ENROLLED = "already_enrolled"
    ALREADY_WAITLISTED = "already_waitlisted"
    INELIGIBLE = "ineligible"
    INVALID = "invalid"
    DROPPED = "dropped"
    REMOVED_FROM_WAITLIST = "removed_from_waitlist"
    NOT_REGISTERED = "not_registered"


@dataclass(frozen=True)
class Result:
    status: Status
    learner_id: str
    message: str
    promoted: tuple[str, ...] = ()


class CourseOffering:
    def __init__(
        self,
        course_id: str,
        capacity: int,
        prerequisites: Iterable[str] = (),
    ) -> None:
        if not course_id:
            raise ValueError("course_id is required")
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self.course_id = course_id
        self.capacity = capacity
        self._prerequisites = frozenset(prerequisites)
        self._completed: dict[str, frozenset[str]] = {}
        self._enrolled: set[str] = set()
        self._waitlist: deque[str] = deque()
        self._lock = threading.RLock()

    # ----- learner data -------------------------------------------------

    def register_learner(
        self, learner_id: str, completed_courses: Iterable[str] = ()
    ) -> None:
        """Create or update a learner's completed-course record.

        Raises ValueError for setup errors. A completion update can make a
        waitlisted learner eligible, so free seats are filled immediately.
        """
        if not learner_id:
            raise ValueError("learner_id is required")
        with self._lock:
            self._completed[learner_id] = frozenset(completed_courses)
            self._fill_seats()

    def is_eligible(self, learner_id: str) -> bool:
        with self._lock:
            completed = self._completed.get(learner_id)
            return completed is not None and self._prerequisites <= completed

    # ----- requests -----------------------------------------------------

    def enroll(self, learner_id: str) -> Result:
        with self._lock:
            if not learner_id or learner_id not in self._completed:
                return Result(Status.INVALID, learner_id or "", "unknown learner")
            if learner_id in self._enrolled:
                return Result(Status.ALREADY_ENROLLED, learner_id, "already enrolled")
            if learner_id in self._waitlist:
                return Result(Status.ALREADY_WAITLISTED, learner_id, "already on waitlist")
            if not self.is_eligible(learner_id):
                return Result(
                    Status.INELIGIBLE, learner_id, "prerequisites not satisfied"
                )
            if len(self._enrolled) < self.capacity:
                self._enrolled.add(learner_id)
                return Result(Status.ENROLLED, learner_id, "enrolled")
            self._waitlist.append(learner_id)
            position = len(self._waitlist)
            return Result(
                Status.WAITLISTED,
                learner_id,
                f"course full; waitlist position {position}",
            )

    def drop(self, learner_id: str) -> Result:
        with self._lock:
            if not learner_id or learner_id not in self._completed:
                return Result(Status.INVALID, learner_id or "", "unknown learner")
            if learner_id in self._enrolled:
                self._enrolled.remove(learner_id)
                promoted = self._fill_seats()
                msg = "dropped"
                if promoted:
                    msg += f"; promoted {', '.join(promoted)}"
                return Result(Status.DROPPED, learner_id, msg, tuple(promoted))
            if learner_id in self._waitlist:
                self._waitlist.remove(learner_id)
                return Result(
                    Status.REMOVED_FROM_WAITLIST,
                    learner_id,
                    "removed from waitlist",
                )
            return Result(
                Status.NOT_REGISTERED,
                learner_id,
                "not enrolled or waitlisted",
            )

    # ----- queries ------------------------------------------------------

    def enrolled(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(sorted(self._enrolled))

    def waitlist(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(self._waitlist)

    def seats_available(self) -> int:
        with self._lock:
            return self.capacity - len(self._enrolled)

    def check_invariants(self) -> None:
        """Raise AssertionError if internal state violates design invariants."""
        with self._lock:
            assert len(self._enrolled) <= self.capacity, "enrollment exceeds capacity"
            assert len(set(self._waitlist)) == len(self._waitlist), (
                "duplicate waitlist entry"
            )
            assert not (self._enrolled & set(self._waitlist)), (
                "learner both enrolled and waitlisted"
            )
            if self.seats_available() > 0:
                assert not any(self.is_eligible(learner) for learner in self._waitlist), (
                    "eligible learner waitlisted while seats are free"
                )

    # ----- internals ----------------------------------------------------

    def _fill_seats(self) -> list[str]:
        """Promote eligible waitlisted learners in FIFO order into free seats.

        Caller must hold the lock. Ineligible learners are skipped and kept in
        their original relative order.
        """
        promoted: list[str] = []
        remaining: deque[str] = deque()
        for learner_id in self._waitlist:
            if len(self._enrolled) < self.capacity and self.is_eligible(learner_id):
                self._enrolled.add(learner_id)
                promoted.append(learner_id)
            else:
                remaining.append(learner_id)
        self._waitlist = remaining
        return promoted
