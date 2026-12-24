"""Scripted demo: python -m course_waitlist"""

from .service import CourseOffering


def main() -> None:
    course = CourseOffering("CS-201", capacity=2, prerequisites={"CS-101"})
    course.register_learner("ana", {"CS-101"})
    course.register_learner("ben", {"CS-101"})
    course.register_learner("cy", {"CS-101"})
    course.register_learner("dee", set())

    steps = [
        ("enroll", "ana"),
        ("enroll", "ben"),
        ("enroll", "cy"),
        ("enroll", "cy"),
        ("enroll", "dee"),
        ("drop", "ana"),
        ("drop", "ana"),
    ]
    for action, learner in steps:
        result = getattr(course, action)(learner)
        print(
            f"{action:>6} {learner:<4} -> "
            f"{result.status.value:<20} {result.message}"
        )

    print("enrolled: ", course.enrolled())
    print("waitlist: ", course.waitlist())
    course.check_invariants()


if __name__ == "__main__":
    main()
