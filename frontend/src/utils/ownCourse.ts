//// Neoffice — added file (no upstream equivalent): someone who manages the courses takes one of them.
//// Since Learning 16.9 they see their editor everywhere: the card of a course shows them a greyed sample of its button, and the address
//// of a lesson leads to the editor. Where the whole team manages the courses, nobody of the team could take one any more.
//// Whoever enrolled for good reads the lessons as any learner. The trial enrolment of « Student view » (« Staff ») stays what it is
//// upstream: its lessons open in the editor, outside Student view.

type OwnEnrolment = { member_type?: string | null } | false | null | undefined

/** Enrolled for good, and not only to try the course in Student view. */
export const takesCourse = (membership: OwnEnrolment): boolean =>
	Boolean(membership && membership.member_type !== 'Staff')

/** A course its own team can take: what keeps a learner out keeps them out too. */
export const isOpenToTeam = (
	course:
		| {
				published?: boolean | number
				paid_course?: boolean | number
				disable_self_learning?: boolean | number
		  }
		| null
		| undefined
): boolean =>
	Boolean(
		course?.published && !course.paid_course && !course.disable_self_learning
	)
