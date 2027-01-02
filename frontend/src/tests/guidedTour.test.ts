//// Neoffice — added file (no upstream equivalent): what counts as a guided tour watched to its end, and what its player may say.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { nextTick, reactive } from 'vue'

const school = reactive<{ data: Record<string, unknown> | null }>({ data: null })
vi.mock('@/stores/settings', () => ({ useSettings: () => ({ settings: school }) }))

import GuidedTour from '@/components/GuidedTour.vue'
import {
	formatSteps,
	getGuidedTourDetails,
	guidedTourFailed,
	guidedTours,
	guidedToursWatched,
	isTourSource,
	recallGuidedTours,
	tourAddress,
	tourOfSource,
} from '@/utils/guidedTour'

const NAME = 'make-a-quotation'
const SOURCE = `tour:${NAME}`
const ENDS = [2.5, 6, 9.25, 14]

const translate = (s: string) => ({ toString: () => s, format: (...a: unknown[]) => s.replace('{0}', String(a[0])) })

let wrapper: VueWrapper
const open = (name = NAME): VueWrapper => {
	wrapper = mount(GuidedTour, {
		props: { name },
		global: { mocks: { __: translate } },
		attachTo: document.body,
	})
	return wrapper
}
const says = async (
	data: unknown,
	from: { source?: unknown; origin?: string } = {}
): Promise<void> => {
	const event = new MessageEvent('message', { data, origin: from.origin ?? window.location.origin })
	const frame = wrapper.find('iframe').element as HTMLIFrameElement
	Object.defineProperty(event, 'source', { value: 'source' in from ? from.source : frame.contentWindow })
	window.dispatchEvent(event)
	await nextTick()
}
const ready = () => says({ type: 'neoffice-tour-ready', ends: ENDS, duration: 14 })
const show = (step: number) => says({ type: 'neoffice-tour-step', step, of: 4 })
const seen = (step: number) => says({ type: 'neoffice-tour-seen', step, of: 4 })
const play = async (...steps: number[]) => {
	for (const step of steps) {
		await show(step)
		await seen(step)
	}
}

beforeEach(() => {
	vi.stubGlobal('__', translate)
	recallGuidedTours([])
	school.data = { guided_tour_player: '/tour' }
})
afterEach(() => {
	wrapper?.unmount()
	vi.useRealTimers()
})

describe('the address of a tour', () => {
	it('is the page the school plays them on, with what a frame needs', () => {
		expect(tourAddress('/tour', NAME, { lang: 'fr', theme: 'dark' })).toBe(
			'/tour?name=make-a-quotation&embed=1&cta=0&lang=fr&theme=dark'
		)
	})

	it.each(['https://example.com/tour', '//example.com/tour', '/\\example.com', 'javascript:alert(1)'])(
		'is never on another site (%s): what the player says decides that a lesson is finished',
		(player) => {
			expect(tourAddress(player, NAME)).toBeNull()
		}
	)

	it.each(['', '../secret', 'a&embed=0', 'https://example.com', 'Name'])('takes a name, nothing else (%s)', (name) => {
		expect(tourAddress('/tour', name)).toBeNull()
	})

	it('is found again in the record of who watched', () => {
		expect(isTourSource(SOURCE)).toBe(true)
		expect(isTourSource('/files/film.mp4')).toBe(false)
		expect(tourOfSource(SOURCE)).toBe(NAME)
	})
})

describe('a school without a player for the tours', () => {
	it.each([{ data: {} }, { data: null }])('shows nothing and waits for nothing ($data)', ({ data }) => {
		school.data = data
		open()
		expect(wrapper.find('iframe').exists()).toBe(false)
		expect(wrapper.text()).toBe('')
		expect(guidedTours.value).toHaveLength(0)
		expect(guidedToursWatched.value).toBe(true)
		expect(guidedTourFailed.value).toBe(false)
	})

	it('shows the tour once its settings have come', async () => {
		school.data = null
		open()
		school.data = { guided_tour_player: '/tour' }
		await nextTick()
		expect(wrapper.find('iframe').attributes('src')).toContain('/tour?name=make-a-quotation&')
		expect(guidedTours.value).toHaveLength(1)
	})
})

describe('a tour is watched when every step was played to its end', () => {
	it('is not before its player has loaded, nor after the first steps', async () => {
		open()
		expect(guidedToursWatched.value).toBe(false)
		await ready()
		await play(1, 2, 3)
		expect(guidedToursWatched.value).toBe(false)
		expect(getGuidedTourDetails()).toEqual([{ source: SOURCE, watch_time: 9.25 }])
	})

	it('is at the end of the last one', async () => {
		open()
		await ready()
		await play(1, 2, 3, 4)
		expect(guidedToursWatched.value).toBe(true)
		expect(getGuidedTourDetails()).toEqual([{ source: SOURCE, watch_time: 14 }])
	})

	it('is not when the learner goes straight to the last step, and says which ones remain', async () => {
		open()
		await ready()
		await play(1)
		await play(4)
		await says({ type: 'neoffice-tour-end' })
		expect(guidedToursWatched.value).toBe(false)
		expect(wrapper.find('[role=status]').text()).toBe('Steps still to watch: 2–3')
		expect(getGuidedTourDetails()).toEqual([{ source: SOURCE, watch_time: 2.5 }])
		await play(3, 2)
		expect(guidedToursWatched.value).toBe(true)
		expect(wrapper.find('[role=status]').exists()).toBe(false)
	})

	it('says nothing of the steps to come while the learner follows them in order', async () => {
		open()
		await ready()
		await play(1, 2)
		await show(3)
		expect(wrapper.find('[role=status]').exists()).toBe(false)
	})

	it('reads several runs of steps', () => {
		expect(formatSteps([2, 3, 4, 7, 9, 10])).toBe('2–4, 7, 9–10')
	})
})

describe('a tour begun on an earlier visit', () => {
	it('goes on from there, the seconds being sent as text', async () => {
		recallGuidedTours([{ source: SOURCE, watch_time: '6.0' }])
		open()
		await ready()
		await play(3)
		await play(4)
		expect(guidedToursWatched.value).toBe(true)
	})

	it('is watched at once when it was watched to its end', async () => {
		open()
		recallGuidedTours([{ source: SOURCE, watch_time: '14.0' }])
		expect(guidedToursWatched.value).toBe(false)
		await ready()
		expect(guidedToursWatched.value).toBe(true)
	})

	it('takes nothing from another tour', async () => {
		recallGuidedTours([{ source: 'tour:other', watch_time: '14' }])
		open()
		await ready()
		expect(guidedToursWatched.value).toBe(false)
		expect(getGuidedTourDetails()).toEqual([])
	})
})

describe('who may speak for the tour', () => {
	it.each([
		['another window', { source: window }],
		['another school', { origin: 'https://example.com' }],
	])('is not %s', async (_who, from) => {
		open()
		await says({ type: 'neoffice-tour-ready', ends: [1] }, from)
		await says({ type: 'neoffice-tour-seen', step: 1 }, from)
		expect(guidedToursWatched.value).toBe(false)
	})

	it('takes the height the player asks for', async () => {
		open()
		await says({ type: 'neoffice-tour-size', height: 612 })
		expect((wrapper.find('iframe').element as HTMLElement).style.height).toBe('612px')
	})

	it('leaves the list with its page', async () => {
		open()
		wrapper.unmount()
		expect(guidedTours.value).toHaveLength(0)
	})
})

describe('a tour that cannot play', () => {
	it('says so, and is taken back when a new try works', async () => {
		open()
		await says({ type: 'neoffice-tour-error' })
		expect(guidedTourFailed.value).toBe(true)
		await ready()
		expect(guidedTourFailed.value).toBe(false)
	})

	it('excuses itself only: the tour beside it is still to be watched', async () => {
		open('no-such-tour')
		await says({ type: 'neoffice-tour-error' })
		const broken = wrapper
		open()
		await ready()
		expect(guidedTourFailed.value).toBe(false)
		expect(guidedToursWatched.value).toBe(false)
		await play(1, 2, 3, 4)
		expect(guidedTourFailed.value).toBe(true)
		broken.unmount()
	})

	it('is given up when its player stays silent', async () => {
		vi.useFakeTimers()
		open()
		vi.advanceTimersByTime(19000)
		expect(guidedTourFailed.value).toBe(false)
		vi.advanceTimersByTime(2000)
		expect(guidedTourFailed.value).toBe(true)
	})
})
