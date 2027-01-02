/**
 * Mounts the real Lesson.vue (harness from lessonLocking.test.ts) to check the
 * hold it places on markLessonProgress, which quizzes and assignments call.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'

const pushMock = vi.hoisted(() => vi.fn())
const callMock = vi.hoisted(() =>
	vi.fn((..._args: unknown[]) => Promise.resolve())
)
const replaceMock = vi.hoisted(() => vi.fn())
const socketOnMock = vi.hoisted(() => vi.fn())
const socketOffMock = vi.hoisted(() => vi.fn())
const created = vi.hoisted(() => ({ list: [] as any[] }))
const players = vi.hoisted(() => ({ list: [] as any[] }))
const settings = vi.hoisted(() => ({
	data: {} as Record<string, unknown>,
	promise: Promise.resolve(),
}))
const stub = vi.hoisted(() => (name: string) => ({
	name,
	template: `<div><slot /></div>`,
}))

vi.mock('vue-router', () => ({
	useRoute: () => ({
		params: { chapterNumber: '1', lessonNumber: '1' },
		query: {},
	}),
	useRouter: () => ({ push: pushMock, replace: replaceMock }),
}))

vi.mock('frappe-ui', async () => {
	const { reactive } = await import('vue')
	const passthrough = (name: string) => ({
		name,
		template: `<div><slot name="prefix" /><slot name="icon" /><slot /><slot name="suffix" /></div>`,
	})
	return {
		createResource: (config: any) => {
			const resource: any = reactive({
				data: null,
				loading: false,
				_config: config,
				submit: vi.fn((_params: any, handlers: any) => {
					// frappe-ui runs the resource-level onSuccess as well as the
					// per-call one; the outline reload lives on the former.
					config?.onSuccess?.(resource.data)
					handlers?.onSuccess?.(resource.data)
					return Promise.resolve()
				}),
				reload: vi.fn(),
				fetch: vi.fn(),
			})
			created.list.push(resource)
			return resource
		},
		createListResource: () =>
			reactive({
				data: [],
				loading: false,
				update: vi.fn(),
				reload: vi.fn(),
				fetch: vi.fn(),
			}),
		call: callMock,
		usePageMeta: vi.fn(),
		toast: { success: vi.fn(), error: vi.fn(), warning: vi.fn() },
		Badge: passthrough('Badge'),
		Button: {
			name: 'Button',
			template: `<button><slot name="prefix" /><slot name="icon" /><slot /><slot name="suffix" /></button>`,
		},
		TabButtons: passthrough('TabButtons'),
		Tooltip: { name: 'Tooltip', template: `<span><slot /></span>` },
	}
})

vi.mock('@editorjs/editorjs', () => ({
	default: class {
		isReady = Promise.resolve()
		destroy = vi.fn()
	},
}))

vi.mock('@/utils', () => ({
	getEditorTools: () => ({}),
	enablePlyr: () => Promise.resolve(players.list),
	highlightText: vi.fn(),
	sanitizeEditorJs: (x: any) => x,
}))

vi.mock('@/stores/session', () => ({
	sessionStore: () => ({ brand: {} }),
}))
vi.mock('@/stores/sidebar', () => ({
	useSidebar: () => ({ isSidebarCollapsed: false }),
}))
vi.mock('@/stores/settings', () => ({
	useSettings: () => ({ settings }),
}))

vi.mock('@/components/LessonContent.vue', () => ({
	default: stub('LessonContent'),
}))
vi.mock('@/components/CourseInstructors.vue', () => ({
	default: stub('CourseInstructors'),
}))
vi.mock('@/components/ProgressBar.vue', () => ({
	default: stub('ProgressBar'),
}))
vi.mock('@/components/Discussions.vue', () => ({
	default: stub('Discussions'),
}))
vi.mock('@/components/CertificationLinks.vue', () => ({
	default: stub('CertificationLinks'),
}))
vi.mock('@/components/CourseOutline.vue', () => ({
	default: stub('CourseOutline'),
}))
vi.mock('@/components/StudentLessonSidebar.vue', () => ({
	default: stub('StudentLessonSidebar'),
}))
vi.mock('@/components/BottomSheet.vue', () => ({
	default: stub('BottomSheet'),
}))
vi.mock('@/components/Layouts/pages/PageHeader.vue', () => ({
	default: stub('PageHeader'),
}))
vi.mock('@/components/HeaderButton.vue', () => ({
	default: stub('HeaderButton'),
}))
vi.mock('@/components/UserAvatar.vue', () => ({
	default: stub('UserAvatar'),
}))
vi.mock('@/components/Notes/Notes.vue', () => ({ default: stub('Notes') }))
vi.mock('@/components/Notes/InlineLessonMenu.vue', () => ({
	default: stub('InlineLessonMenu'),
}))

// Mirrors src/translation.js: a message with {0}-style placeholders returns a
// formatter object, not a string. A stub that always returns the string hides a
// real "__(...).format is not a function" crash.
const translateStub = (s: string) =>
	/{\d+}/.test(s)
		? {
				format: (...args: unknown[]) =>
					s.replace(/{(\d+)}/g, (match, index) =>
						args[Number(index)] === undefined
							? match
							: String(args[Number(index)])
					),
		  }
		: s

vi.stubGlobal('__', translateStub)

import Lesson from '@/pages/Lesson.vue'
import { markLessonProgress } from '@/utils/markLessonProgress'
//// Neoffice — the guided tours (see the last describe).
import {
	guidedTours,
	registerGuidedTour,
	unregisterGuidedTour,
	type GuidedTour,
} from '@/utils/guidedTour'

const SAVE_PROGRESS =
	'lms.lms.doctype.course_lesson.course_lesson.save_progress'

const findResource = (url: string) =>
	created.list.find((resource) => resource._config.url === url)

async function mountLesson(
	props: { chapterNumber: string; lessonNumber: string } = {
		chapterNumber: '1',
		lessonNumber: '1',
	},
	user: { name: string } | null = { name: 'student@example.com' }
) {
	const wrapper = mount(Lesson, {
		props: { courseName: 'COURSE-1', ...props },
		global: {
			mocks: { __: translateStub },
			provide: {
				$user: { data: user },
				$socket: { on: socketOnMock, off: socketOffMock },
			},
		},
	})
	await flushPromises()
	return wrapper
}

class FakePlayer {
	source = 'https://www.youtube.com/watch?v=abc'
	currentTime = 0
	duration = 100
	embed = { seekTo: vi.fn() }
	play = vi.fn()
	pause = vi.fn()
	private handlers: Record<string, ((event: object) => void)[]> = {}
	on(event: string, handler: (event: object) => void): void {
		;(this.handlers[event] ??= []).push(handler)
	}
	emit(event: string): void {
		this.handlers[event]?.forEach((handler) => handler({}))
	}
}

const enrolledLesson = {
	name: 'L1',
	title: 'Lesson 1',
	course_title: 'Course 1',
	chapter_title: 'Chapter 1',
	prev: null,
	next: null,
	instructors: [],
	membership: { name: 'ENR-1', progress: 0 },
	progress: 0,
}

const markCalls = () =>
	callMock.mock.calls.filter(
		([method]) => method === 'lms.lms.api.mark_lesson_progress'
	)

const openLesson = async (enforceVideo: number): Promise<FakePlayer> => {
	settings.data = { enforce_video_completion: enforceVideo }
	const player = new FakePlayer()
	players.list = [player]
	wrapper = await mountLesson()
	findResource('lms.lms.utils.get_lesson').data = { ...enrolledLesson }
	await flushPromises()
	return player
}

let wrapper: VueWrapper

beforeEach(() => {
	created.list.length = 0
	callMock.mockClear()
	window.history.pushState({}, '', '/lms/courses/COURSE-1/learn/1-1')
})

afterEach(() => wrapper?.unmount())

// Regression from #2426: a quiz or assignment submit completed an
// enforced-video lesson before the video ended. Added on fix/course-progress-enforcement (no PR yet).
describe('a quiz or assignment submit on an enforced-video lesson', () => {
	it('does not complete the lesson before the video ends', async () => {
		await openLesson(1)
		markLessonProgress()
		expect(markCalls()).toHaveLength(0)
	})

	it('completes the lesson once the video has ended', async () => {
		const player = await openLesson(1)
		player.emit('ended')
		expect(findResource(SAVE_PROGRESS).submit).toHaveBeenCalled()
		markLessonProgress()
		expect(markCalls()).toHaveLength(1)
	})

	it('completes the lesson straight away when video is not enforced', async () => {
		await openLesson(0)
		markLessonProgress()
		expect(markCalls()).toHaveLength(1)
	})

	it('stops waiting once the page is left', async () => {
		await openLesson(1)
		wrapper.unmount()
		markLessonProgress()
		expect(markCalls()).toHaveLength(1)
	})
})

// Regression on this branch only, no upstream PR: a revisit had to re-watch the video.
// Added on fix/course-progress-enforcement (no PR yet).
describe('an enforced video resumed at its end', () => {
	const resumeAt = async (watchTime: number, duration = 100) => {
		const player = await openLesson(1)
		player.duration = duration
		findResource('lms.lms.utils.get_lesson').data = {
			...enrolledLesson,
			name: 'L1-revisit',
			videos: [{ source: player.source, watch_time: watchTime }],
		}
		await flushPromises()
		player.emit('ready')
		return findResource(SAVE_PROGRESS).submit
	}

	it('completes the lesson without a re-watch', async () => {
		expect(await resumeAt(100)).toHaveBeenCalled()
	})

	it('does not complete a lesson resumed part-way through', async () => {
		expect(await resumeAt(40)).not.toHaveBeenCalled()
	})

	// Bunny reports its duration only with timeupdate, so it is 0 at ready.
	it('completes once a player with no duration at ready reports one', async () => {
		const submit = await resumeAt(100, 0)
		expect(submit).not.toHaveBeenCalled()
		const player = players.list[0]
		player.duration = 100
		player.emit('timeupdate')
		player.emit('timeupdate')
		expect(submit).toHaveBeenCalledTimes(1)
	})
})

// Regression on this branch only, no upstream PR: an uploaded video resumed at its
// end re-held completion, so a later quiz or assignment submit did nothing.
// Added on fix/course-progress-enforcement (no PR yet).
describe('an uploaded video already loaded when resumed', () => {
	const SRC = 'https://example.com/files/intro.mp4'

	//// Neoffice — watchTime now also takes the text the server sends, and source lets a test resume on another address of the same school (28eae005b "fix(lessons): a film watched on an earlier visit finishes its lesson").
	const resumeUploadedAt = async (watchTime: number | string, source = SRC) => {
		const video = document.createElement('video')
		video.src = SRC
		Object.defineProperty(video, 'readyState', { value: 1 })
		Object.defineProperty(video, 'duration', { value: 100 })
		document.body.appendChild(video)
		settings.data = { enforce_video_completion: 1 }
		players.list = []
		wrapper = await mountLesson()
		findResource('lms.lms.utils.get_lesson').data = {
			...enrolledLesson,
			//// Neoffice — see the marker above: source and watchTime now come from the caller instead of the fixed SRC and a number.
			videos: [{ source, watch_time: watchTime }],
		}
		await flushPromises()
	}

	afterEach(() => (document.body.innerHTML = ''))

	it('lets a later submit complete the lesson once watched to the end', async () => {
		await resumeUploadedAt(100)
		markLessonProgress()
		expect(markCalls()).toHaveLength(1)
	})

	it('still holds completion when resumed part-way through', async () => {
		await resumeUploadedAt(40)
		markLessonProgress()
		expect(markCalls()).toHaveLength(0)
	})

	//// Neoffice — `watch_time` is a Data field: the server sends text. The tests above pass a number, which it never does.
	it('reads the watch time as the server sends it, a text', async () => {
		await resumeUploadedAt('100.0')
		markLessonProgress()
		expect(markCalls()).toHaveLength(1)
	})

	it('still holds completion on a text that says part-way through', async () => {
		await resumeUploadedAt('40.5')
		markLessonProgress()
		expect(markCalls()).toHaveLength(0)
	})

	//// Neoffice — the same school answers on two addresses: a film watched on one is watched on the other.
	it('knows the film again on the other address of the same school', async () => {
		await resumeUploadedAt('100.0', 'https://learn.example.org/files/intro.mp4')
		markLessonProgress()
		expect(markCalls()).toHaveLength(1)
	})

	//// Neoffice — any seek, even to 0, takes the poster away and leaves the first image of the film's opening, half drawn.
	it('leaves the poster of a film watched to its end', async () => {
		const seeks: number[] = []
		vi.spyOn(HTMLMediaElement.prototype, 'currentTime', 'set').mockImplementation((t) => void seeks.push(t))
		await resumeUploadedAt('100.0')
		expect(seeks).toEqual([])
		await resumeUploadedAt('40.5')
		expect(seeks).toContain(40.5)
		vi.restoreAllMocks()
	})

	it('does not take another film for this one', async () => {
		await resumeUploadedAt('100.0', 'https://example.com/files/other.mp4')
		markLessonProgress()
		expect(markCalls()).toHaveLength(0)
	})
})

//// Neoffice — a lesson may hold two films (the presentation of the course, then its own): it is finished when both are watched,
//// whatever the visit on which each one was.
describe('a lesson with two uploaded films, one watched on an earlier visit', () => {
	const film = (name: string): HTMLVideoElement => {
		const video = document.createElement('video')
		video.src = `https://example.com/files/${name}.mp4`
		Object.defineProperty(video, 'readyState', { value: 1 })
		Object.defineProperty(video, 'duration', { value: 100 })
		document.body.appendChild(video)
		return video
	}
	const comeBack = async (): Promise<HTMLVideoElement> => {
		film('presentation')
		const second = film('lesson')
		settings.data = { enforce_video_completion: 1 }
		players.list = []
		wrapper = await mountLesson()
		findResource('lms.lms.utils.get_lesson').data = {
			...enrolledLesson,
			videos: [{ source: 'https://example.com/files/presentation.mp4', watch_time: '100.0' }],
		}
		await flushPromises()
		return second
	}

	afterEach(() => (document.body.innerHTML = ''))

	it('waits for the second film', async () => {
		await comeBack()
		expect(findResource(SAVE_PROGRESS).submit).not.toHaveBeenCalled()
		markLessonProgress()
		expect(markCalls()).toHaveLength(0)
	})

	it('is finished at the end of the second one, without the first again', async () => {
		const second = await comeBack()
		second.currentTime = 100
		second.dispatchEvent(new Event('ended'))
		expect(findResource(SAVE_PROGRESS).submit).toHaveBeenCalled()
	})
})

describe('a Bunny Stream lesson', () => {
	const BUNNY = 'https://player.mediadelivery.net/embed/123/abc-def'

	const openBunnyLesson = async (): Promise<HTMLIFrameElement> => {
		const iframe = document.createElement('iframe')
		iframe.src = BUNNY
		document.body.appendChild(iframe)
		settings.data = { enforce_video_completion: 1 }
		players.list = []
		wrapper = await mountLesson()
		findResource('lms.lms.utils.get_lesson').data = { ...enrolledLesson }
		await flushPromises()
		return iframe
	}

	afterEach(() => (document.body.innerHTML = ''))

	it('is tracked as the lesson video', async () => {
		await openBunnyLesson()
		markLessonProgress()
		expect(markCalls()).toHaveLength(0)
	})

	it('completes the lesson when the player reports ended', async () => {
		const iframe = await openBunnyLesson()
		window.dispatchEvent(
			new MessageEvent('message', {
				data: JSON.stringify({ context: 'player.js', event: 'ended' }),
				origin: 'https://player.mediadelivery.net',
				source: iframe.contentWindow,
			})
		)
		expect(findResource(SAVE_PROGRESS).submit).toHaveBeenCalled()
	})
})

//// Neoffice — a guided tour is the film of its lesson, in a frame: neither a <video> nor a Plyr player (utils/guidedTour.ts).
describe('a lesson whose film is a guided tour', () => {
	const ENDS = [3, 8, 12]
	const WATCH = 'lms.lms.api.track_video_watch_duration'
	let tour: GuidedTour

	const openTour = async (
		{ enforce = 1, before, early }: { enforce?: number; before?: string; early?: (tour: GuidedTour) => void } = {}
	): Promise<void> => {
		settings.data = { enforce_video_completion: enforce }
		players.list = []
		wrapper = await mountLesson()
		findResource('lms.lms.utils.get_lesson').data = {
			...enrolledLesson,
			videos: before ? [{ source: 'tour:make-a-quotation', watch_time: before }] : [],
		}
		// The component registers when the content of the lesson is drawn, before the page has done its setup.
		tour = registerGuidedTour('make-a-quotation')
		early?.(tour)
		await flushPromises()
	}
	const watchAll = async (): Promise<void> => {
		tour.ends = ENDS
		tour.seen.push(1, 2, 3)
		await flushPromises()
	}
	const saved = () => findResource(SAVE_PROGRESS).submit
	const written = () => callMock.mock.calls.filter(([method]) => method === WATCH).map(([, args]) => (args as any).videos)

	afterEach(() => {
		guidedTours.value.slice().forEach(unregisterGuidedTour)
		document.body.innerHTML = ''
	})

	it('waits for the tour: a passed quiz does not finish it', async () => {
		await openTour()
		tour.ends = ENDS
		tour.seen.push(1, 2)
		await flushPromises()
		markLessonProgress()
		expect(markCalls()).toHaveLength(0)
		expect(saved()).not.toHaveBeenCalled()
	})

	it('is finished with the last step, and writes that it was watched', async () => {
		await openTour()
		await watchAll()
		expect(saved()).toHaveBeenCalledTimes(1)
		expect(written().at(-1)).toEqual([{ source: 'tour:make-a-quotation', watch_time: 12 }])
		markLessonProgress()
		expect(markCalls()).toHaveLength(1)
	})

	it('does not wait for a tour watched on an earlier visit', async () => {
		await openTour({ before: '12.0' })
		tour.ends = ENDS
		await flushPromises()
		markLessonProgress()
		expect(markCalls()).toHaveLength(1)
	})

	it('nor when its player was quicker than the page', async () => {
		await openTour({ before: '12.0', early: (t) => (t.ends = ENDS) })
		markLessonProgress()
		expect(markCalls()).toHaveLength(1)
	})

	it('waits for a film beside the tour', async () => {
		const film = document.createElement('video')
		film.src = 'https://example.com/files/intro.mp4'
		Object.defineProperty(film, 'duration', { value: 100 })
		document.body.appendChild(film)
		await openTour()
		await watchAll()
		expect(saved()).not.toHaveBeenCalled()
		film.dispatchEvent(new Event('ended'))
		expect(saved()).toHaveBeenCalledTimes(1)
	})

	it('waits for the tour beside a film', async () => {
		const film = document.createElement('video')
		film.src = 'https://example.com/files/intro.mp4'
		Object.defineProperty(film, 'duration', { value: 100 })
		document.body.appendChild(film)
		await openTour()
		film.dispatchEvent(new Event('ended'))
		expect(saved()).not.toHaveBeenCalled()
		await watchAll()
		expect(saved()).toHaveBeenCalledTimes(1)
	})

	it.each(['before', 'after'])('does not hold the lesson for a tour that cannot play (said %s the page is ready)', async (when) => {
		vi.spyOn(console, 'warn').mockImplementation(() => {})
		const fail = (t: GuidedTour) => void (t.failed = true)
		await openTour(when === 'before' ? { early: fail } : {})
		if (when === 'after') fail(guidedTours.value[0])
		await flushPromises()
		markLessonProgress()
		expect(markCalls()).toHaveLength(1)
	})
})
