import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { reactive } from 'vue'

const { passthrough, outline } = vi.hoisted(() => ({
	passthrough: { template: `<div><slot /></div>` },
	outline: { data: null as unknown, reload: () => {} },
}))

vi.mock('frappe-ui', () => ({
	Alert: {
		props: ['title', 'description'],
		template: `<div class="alert">{{ title }} {{ description }}</div>`,
	},
	//// Neoffice — the variant, for our test of the certificate at the end
	Button: {
		props: ['variant'],
		template: `<button :data-variant="variant"><slot name="prefix" /><slot /></button>`,
	},
	Tooltip: passthrough,
	call: vi.fn(),
	createResource: (opts: { url: string }) =>
		opts.url.endsWith('get_course_outline')
			? outline
			: //// Neoffice — `fetch` and `data` for the shop route resource (lms.lms.neoffice_commerce.get_shop_route) our card reads.
			  { submit: vi.fn(), fetch: vi.fn(), data: null },
	toast: { success: vi.fn(), warning: vi.fn() },
}))
vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }) }))
vi.mock('@/components/CertificationLinks.vue', () => ({
	default: { render: () => null },
}))
vi.mock('@/components/VideoPreview.vue', () => ({
	default: { render: () => null },
}))

import CourseCardOverlay from '@/components/CourseCardOverlay.vue'

const lessons = (done: number, total: number) =>
	Array.from({ length: total }, (_, i) => ({ is_complete: i < done }))

const mountWith = (data: Record<string, unknown>, outlineData: unknown) => {
	outline.data = outlineData
	return mount(CourseCardOverlay, {
		props: {
			course: reactive({ data: { name: 'COURSE-1', ...data } }),
		} as never,
		global: {
			provide: { $user: { data: { name: 'learner@example.com' } } },
			mocks: { __: globalThis.__ },
		},
	})
}

// Regression: course page showed no progress to an enrolled learner (#3014, fixed in #3039).
describe('the learner progress in the course side card', () => {
	it('shows the bar, the lesson count and Continue once started', () => {
		const wrapper = mountWith(
			{ lessons: 14, membership: { progress: 85.714 } },
			[{ lessons: lessons(5, 6) }, { lessons: lessons(7, 8) }]
		)

		expect(
			wrapper.find('[role="progressbar"]').attributes('aria-valuenow')
		).toBe('86')
		expect(wrapper.text()).toContain('12 of 14 lessons completed')
		expect(wrapper.text()).toContain('Continue Learning')
		expect(wrapper.text()).not.toContain('Start Learning')
	})

	it('says Start Learning before the first lesson is done', () => {
		const wrapper = mountWith({ lessons: 14, membership: { progress: 0 } }, [
			{ lessons: lessons(0, 14) },
		])

		expect(wrapper.text()).toContain('0 of 14 lessons completed')
		expect(wrapper.text()).toContain('Start Learning')
		expect(wrapper.text()).not.toContain('Continue Learning')
	})

	// Regression: count came from stale stored % x current total (#3014, fixed in #3039).
	it('counts completed lessons, not the stored percentage', () => {
		const wrapper = mountWith({ lessons: 15, membership: { progress: 50 } }, [
			{ lessons: lessons(4, 15) },
		])

		expect(wrapper.text()).toContain('4 of 15 lessons completed')
	})
})

// Guards the self-learning-off message overflowing the side card as a one-line
// badge. Added on quiz-no-access-message.
describe('a course without self-enrollment', () => {
	it('tells the learner to ask the administrator', () => {
		const wrapper = mountWith({ disable_self_learning: 1 }, [])

		expect(wrapper.find('.alert').exists()).toBe(true)
		expect(wrapper.text()).toContain(
			'Contact the Administrator to enroll for this course'
		)
	})
})

//// Neoffice — the learner who has done every lesson looks for the certificate: it was a grey button under a solid « Continue ».
describe('the certificate of a course that is done', () => {
	const variants = (progress: number) => {
		const wrapper = mountWith(
			{ enable_certification: 1, membership: { progress } },
			[{ lessons: lessons(progress === 100 ? 15 : 14, 15) }]
		)
		return Object.fromEntries(
			wrapper
				.findAll('button')
				.map((b) => [b.text().trim(), b.attributes('data-variant')])
		)
	}

	it('is the solid button once every lesson is done', () => {
		expect(variants(100)).toEqual({
			'Continue Learning': 'subtle',
			'Get Certificate': 'solid',
		})
	})

	it('leaves Continue the solid button until then', () => {
		expect(variants(93.333)).toEqual({ 'Continue Learning': 'solid' })
	})
})
