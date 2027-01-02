//// Neoffice — added file (no upstream equivalent).
// A guided tour in a lesson, `{{ GuidedTour("make-a-quotation") }}`: the real film of the software cut in steps, with its
// chapters, that the learner watches or does (« Watch » / « Do it with Nora »). Its player is a page of the school, in a frame:
// neither a <video> nor a Plyr instance, and it is no single film either, since a step can be jumped over. It says which
// steps were played to their end (components/GuidedTour.vue listens); this file keeps them, and tells the page of the lesson
// when the whole tour was watched, what remains, and how far to write in LMS Video Watch Duration.
//
// What is written is a number of seconds, as for a film: up to where everything was watched. So a tour left halfway resumes its
// count on the next visit, and the statistics of the lesson keep their meaning.
//
// Only the school that teaches the software has such tours and a player for them: it says where in its settings
// (`guided_tour_player`, lms/lms/neoffice_guided_tour.py). Anywhere else there is no address, and the macro shows nothing.
import { computed, ref } from 'vue'

export interface GuidedTour {
	source: string
	/** Where each step ends, in seconds of the film. Empty until the player has loaded the tour. */
	ends: number[]
	/** The steps (from 1) played to their end on this visit, in any order. */
	seen: number[]
	/** The furthest step shown on this visit; one more than the last once the end was reached. */
	reached: number
	/** Up to where everything was watched on an earlier visit, in seconds. */
	before: number
	failed: boolean
}

interface WatchedRow {
	source: string
	watch_time: number | string
}

/** How a tour is named in LMS Video Watch Duration, beside the address of a film and `infomaniak:<media>`. */
const SOURCE = 'tour:'
export const isTourSource = (source?: string | null): boolean =>
	Boolean(source?.startsWith(SOURCE))

/**
 * The address of a tour, ready for a frame; nothing on a school without a player. The player is a page of this very school: what it
 * says decides that a lesson is finished.
 */
export const tourAddress = (
	player: string | null | undefined,
	name: string,
	options: Record<string, string> = {}
): string | null => {
	if (!player || !/^\/(?![/\\])/.test(player)) return null
	if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(name)) return null
	return `${player}?${new URLSearchParams({ name, embed: '1', cta: '0', ...options })}`
}

/** The name of the tour a row of LMS Video Watch Duration speaks of. */
export const tourOfSource = (source: string): string => source.slice(SOURCE.length)

export const guidedTours = ref<GuidedTour[]>([])
let watchedBefore: Record<string, number> = {}

// A tour in the editor's blocks is mounted outside the page of the lesson, and before or after it: both read this one list.
export const registerGuidedTour = (name: string): GuidedTour => {
	const source = SOURCE + name
	guidedTours.value.push({
		source,
		ends: [],
		seen: [],
		reached: 0,
		before: watchedBefore[source] ?? 0,
		failed: false,
	})
	return guidedTours.value[guidedTours.value.length - 1]
}

export const unregisterGuidedTour = (tour: GuidedTour): void => {
	guidedTours.value = guidedTours.value.filter((other) => other !== tour)
}

/** What the learner had watched in this lesson, from LMS Video Watch Duration (the server sends the seconds as text). */
export const recallGuidedTours = (rows?: WatchedRow[] | null): void => {
	watchedBefore = Object.fromEntries(
		(rows ?? [])
			.filter((row) => isTourSource(row.source))
			.map((row) => [row.source, Number(row.watch_time) || 0])
	)
	guidedTours.value.forEach((tour) => (tour.before = watchedBefore[tour.source] ?? 0))
}

// The seconds went through a text: a hundredth is not a missed step.
const isSeen = (tour: GuidedTour, step: number): boolean =>
	tour.seen.includes(step) || tour.ends[step - 1] <= tour.before + 0.05

export const isTourWatched = (tour: GuidedTour): boolean =>
	tour.ends.length > 0 && tour.ends.every((_end, index) => isSeen(tour, index + 1))

/** Up to where everything was watched: the end of the last step before the first one missed. */
export const watchedSeconds = (tour: GuidedTour): number => {
	const missed = tour.ends.findIndex((_end, index) => !isSeen(tour, index + 1))
	if (missed === 0 || !tour.ends.length) return tour.before
	return Math.max(tour.before, tour.ends[missed === -1 ? tour.ends.length - 1 : missed - 1])
}

/** The steps the learner jumped over: those not watched, before the furthest one shown. */
export const jumpedSteps = (tour: GuidedTour): number[] =>
	tour.ends
		.map((_end, index) => index + 1)
		.filter((step) => step < tour.reached && !isSeen(tour, step))

/** [2, 3, 4, 7] reads « 2–4, 7 ». */
export const formatSteps = (steps: number[]): string => {
	const runs: number[][] = []
	for (const step of steps) {
		const run = runs[runs.length - 1]
		if (run && step === run[run.length - 1] + 1) run.push(step)
		else runs.push([step])
	}
	return runs
		.map((run) => (run.length > 1 ? `${run[0]}–${run[run.length - 1]}` : `${run[0]}`))
		.join(', ')
}

/** No tour in the lesson: nothing to wait for. */
export const guidedToursWatched = computed<boolean>(() =>
	guidedTours.value.every(isTourWatched)
)
/** A tour cannot play and every other one was watched. One that plays is still waited for: a wrong name beside it excuses nobody. */
export const guidedTourFailed = computed<boolean>(
	() =>
		guidedTours.value.some((tour) => tour.failed) &&
		guidedTours.value.every((tour) => tour.failed || isTourWatched(tour))
)

/** Same shape as getVideoDetails() on the page of the lesson. A tour not started leaves no row. */
export const getGuidedTourDetails = (): { source: string; watch_time: number }[] =>
	guidedTours.value
		.map((tour) => ({ source: tour.source, watch_time: watchedSeconds(tour) }))
		.filter((row) => row.watch_time > 0)
