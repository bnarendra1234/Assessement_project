import threading
import unittest

from course_waitlist import CourseOffering, Status


def make_course(capacity=2, learners=("ana", "ben", "cy", "dee")):
    course = CourseOffering("CS-201", capacity=capacity, prerequisites={"CS-101"})
    for learner in learners:
        course.register_learner(learner, {"CS-101"})
    return course


class CapacityTests(unittest.TestCase):
    def test_enrolls_when_capacity_remains(self):
        course = make_course(capacity=2)
        self.assertEqual(course.enroll("ana").status, Status.ENROLLED)
        self.assertEqual(course.enroll("ben").status, Status.ENROLLED)
        self.assertEqual(course.enrolled(), ("ana", "ben"))
        self.assertEqual(course.seats_available(), 0)

    def test_full_course_waitlists_eligible_learner_in_order(self):
        course = make_course(capacity=1)
        course.enroll("ana")
        first = course.enroll("ben")
        second = course.enroll("cy")
        self.assertEqual(first.status, Status.WAITLISTED)
        self.assertIn("position 1", first.message)
        self.assertEqual(second.status, Status.WAITLISTED)
        self.assertIn("position 2", second.message)
        self.assertEqual(course.waitlist(), ("ben", "cy"))
        course.check_invariants()


class DuplicateRequestTests(unittest.TestCase):
    def test_duplicate_enrollment_is_rejected_without_change(self):
        course = make_course(capacity=2)
        course.enroll("ana")
        result = course.enroll("ana")
        self.assertEqual(result.status, Status.ALREADY_ENROLLED)
        self.assertEqual(course.enrolled(), ("ana",))
        self.assertEqual(course.seats_available(), 1)

    def test_duplicate_waitlist_request_creates_no_second_record(self):
        course = make_course(capacity=1)
        course.enroll("ana")
        course.enroll("ben")
        for _ in range(3):
            result = course.enroll("ben")
            self.assertEqual(result.status, Status.ALREADY_WAITLISTED)
        self.assertEqual(course.waitlist(), ("ben",))
        course.check_invariants()


class FifoPromotionTests(unittest.TestCase):
    def test_drop_promotes_earliest_eligible_waitlisted_learner(self):
        course = make_course(capacity=1)
        course.enroll("ana")
        course.enroll("ben")
        course.enroll("cy")
        result = course.drop("ana")
        self.assertEqual(result.status, Status.DROPPED)
        self.assertEqual(result.promoted, ("ben",))
        self.assertEqual(course.enrolled(), ("ben",))
        self.assertEqual(course.waitlist(), ("cy",))
        course.check_invariants()

    def test_promotion_order_matches_queue_order_across_several_drops(self):
        course = make_course(capacity=1, learners=("a", "b", "c", "d"))
        for learner in ("a", "b", "c", "d"):
            course.enroll(learner)
        promoted = []
        for learner in ("a", "b", "c"):
            promoted.extend(course.drop(learner).promoted)
        self.assertEqual(promoted, ["b", "c", "d"])
        course.check_invariants()


class PrerequisiteTests(unittest.TestCase):
    def test_ineligible_learner_is_not_enrolled_or_waitlisted(self):
        course = make_course(capacity=1, learners=("ana",))
        course.register_learner("nope", set())
        self.assertEqual(course.enroll("nope").status, Status.INELIGIBLE)
        course.enroll("ana")
        self.assertEqual(course.enroll("nope").status, Status.INELIGIBLE)
        self.assertEqual(course.waitlist(), ())
        self.assertNotIn("nope", course.enrolled())

    def test_ineligible_learner_at_queue_front_is_skipped_and_retained(self):
        course = make_course(capacity=1, learners=("ana", "ben", "cy"))
        course.enroll("ana")
        course.enroll("ben")
        course.enroll("cy")
        course.register_learner("ben", set())
        self.assertEqual(course.waitlist(), ("ben", "cy"))
        result = course.drop("ana")
        self.assertEqual(result.promoted, ("cy",))
        self.assertEqual(course.enrolled(), ("cy",))
        self.assertEqual(course.waitlist(), ("ben",))
        course.check_invariants()

    def test_retained_learner_is_promoted_once_eligible_again(self):
        course = make_course(capacity=1, learners=("ana", "ben"))
        course.enroll("ana")
        course.enroll("ben")
        course.register_learner("ben", set())
        course.drop("ana")
        self.assertEqual(course.enrolled(), ())
        self.assertEqual(course.seats_available(), 1)
        course.check_invariants()
        course.register_learner("ben", {"CS-101"})
        self.assertEqual(course.enrolled(), ("ben",))
        self.assertEqual(course.waitlist(), ())
        course.check_invariants()


class InvalidAndRepeatedDropTests(unittest.TestCase):
    def test_unknown_or_empty_learner_returns_invalid(self):
        course = make_course(capacity=1)
        self.assertEqual(course.enroll("ghost").status, Status.INVALID)
        self.assertEqual(course.enroll("").status, Status.INVALID)
        self.assertEqual(course.drop("ghost").status, Status.INVALID)
        self.assertEqual(course.enrolled(), ())
        course.check_invariants()

    def test_repeated_drop_is_clear_and_changes_nothing(self):
        course = make_course(capacity=1)
        course.enroll("ana")
        course.enroll("ben")
        first = course.drop("ana")
        second = course.drop("ana")
        self.assertEqual(first.status, Status.DROPPED)
        self.assertEqual(second.status, Status.NOT_REGISTERED)
        self.assertEqual(course.enrolled(), ("ben",))
        self.assertEqual(course.waitlist(), ())
        course.check_invariants()

    def test_dropping_a_waitlisted_learner_removes_only_that_entry(self):
        course = make_course(capacity=1)
        course.enroll("ana")
        course.enroll("ben")
        course.enroll("cy")
        result = course.drop("ben")
        self.assertEqual(result.status, Status.REMOVED_FROM_WAITLIST)
        self.assertEqual(result.promoted, ())
        self.assertEqual(course.waitlist(), ("cy",))
        self.assertEqual(course.enrolled(), ("ana",))
        course.check_invariants()


class ConcurrencyTests(unittest.TestCase):
    def test_concurrent_distinct_enrollments_never_exceed_capacity(self):
        learners = [f"s{i}" for i in range(60)]
        course = make_course(capacity=10, learners=learners)
        barrier = threading.Barrier(len(learners))

        def attempt(learner):
            barrier.wait()
            course.enroll(learner)

        threads = [threading.Thread(target=attempt, args=(learner,)) for learner in learners]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(len(course.enrolled()), 10)
        self.assertEqual(len(course.waitlist()), 50)
        self.assertEqual(len(set(course.enrolled()) | set(course.waitlist())), 60)
        course.check_invariants()

    def test_concurrent_duplicate_requests_create_one_record(self):
        course = make_course(capacity=1, learners=("ana", "ben"))
        course.enroll("ana")
        barrier = threading.Barrier(20)

        def attempt():
            barrier.wait()
            course.enroll("ben")

        threads = [threading.Thread(target=attempt) for _ in range(20)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(course.waitlist(), ("ben",))
        course.check_invariants()


class ConstructionTests(unittest.TestCase):
    def test_rejects_non_positive_capacity(self):
        with self.assertRaises(ValueError):
            CourseOffering("CS-201", capacity=0)


if __name__ == "__main__":
    unittest.main()
