//// Neoffice — added file (no upstream equivalent): the button of a course for someone who manages it (TakeOwnCourse.vue).
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'

const { call, push, submit, toast } = vi.hoisted(() => ({
	call: vi.fn(),
	push: vi.fn(),
	submit: vi.fn(),
	toast: { success: vi.fn(), error: vi.fn() },
}))

vi.mock('frappe-ui', () => ({
	Button: {
		props: ['variant', 'route', 'loading'],
		template: `<button :data-variant="variant" :data-route="JSON.stringify(route || null)" :data-loading="String(!!loading)"><slot name="prefix" /><slot /></button>`,
	},
	call,
	createResource: () => ({ submit, loading: false }),
	toast,
}))
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('@/components/ProgressBar.vue', () => ({
	default: { props: ['progress'], template: `<p>{{ progress }}</p>` },
}))

import TakeOwnCourse from '@/components/Courses/TakeOwnCourse.vue'

const OPEN = { name: 'COURSE-1', published: 1, lessons: 3 }
const reload = vi.fn()

const card = (data: Record<string, unknown> | null) =>
	mount(TakeOwnCourse, {
		props: { course: reactive({ data, reload }) } as never,
		slots: { default: '<i>the sample of upstream</i>' },
		global: { mocks: { __: globalThis.__ } },
	})
const buttons = (wrapper: ReturnType<typeof card>) =>
	wrapper.findAll('button').map((b) => b.text().trim())

describe('the button of a course for someone who manages it', () => {
	beforeEach(() => {
		vi.clearAllMocks()
		call.mockResolvedValue(undefined)
	})

	it('enrols them, then opens the first lesson', async () => {
		const wrapper = card(OPEN)
		expect(buttons(wrapper)).toEqual(['Enroll Now'])
		await wrapper.get('button').trigger('click')
		await flushPromises()
		expect(call).toHaveBeenCalledWith(
			'lms.lms.neoffice_own_course.take_course',
			{ course: 'COURSE-1' }
		)
		expect(push.mock.calls[0][0]).toMatchObject({
			name: 'Lesson',
			params: { courseName: 'COURSE-1', chapterNumber: 1, lessonNumber: 1 },
		})
	})

	it('offers it too to who only tried the course in Student view', () => {
		expect(
			buttons(
				card({ ...OPEN, membership: { progress: 40, member_type: 'Staff' } })
			)
		).toEqual(['Enroll Now'])
	})

	it('says why when it is refused, and can be pressed again', async () => {
		call.mockRejectedValue({ messages: ['No'] })
		const wrapper = card(OPEN)
		await wrapper.get('button').trigger('click')
		await flushPromises()
		expect(toast.error).toHaveBeenCalled()
		expect(push).not.toHaveBeenCalled()
		expect(wrapper.get('button').attributes('data-loading')).toBe('false')
	})

	it.each([
		['a draft', { published: 0 }],
		['a course that is sold', { paid_course: 1 }],
		['a course closed to self-learning', { disable_self_learning: 1 }],
	])('keeps the sample of upstream on %s', (_case, terms) => {
		const wrapper = card({ ...OPEN, ...terms })
		expect(buttons(wrapper)).toEqual([])
		expect(wrapper.text()).toContain('the sample of upstream')
	})

	it('goes on where they were', () => {
		const wrapper = card({
			...OPEN,
			current_lesson: '2-3',
			membership: { progress: 40, member_type: 'Student' },
		})
		expect(buttons(wrapper)).toEqual(['Continue Learning'])
		expect(
			JSON.parse(wrapper.get('button').attributes('data-route')!).params
		).toEqual({ courseName: 'COURSE-1', chapterNumber: '2', lessonNumber: '3' })
	})

	it('gives the certificate once the course is done', async () => {
		const wrapper = card({
			...OPEN,
			enable_certification: 1,
			membership: { progress: 100, member_type: 'Student' },
		})
		expect(buttons(wrapper)).toEqual(['Continue Learning', 'Get Certificate'])
		await wrapper.findAll('button')[1].trigger('click')
		expect(submit).toHaveBeenCalledWith({ course: 'COURSE-1' })
	})
})
