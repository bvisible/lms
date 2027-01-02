//// Neoffice — added file (no upstream equivalent): QuizBlock.vue, the window a lesson opens its quiz in. Once the quiz is passed,
//// « Continue » closes the window and opens the next lesson when the page says it is open, « Finish » only closes the window.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import type { VueWrapper } from '@vue/test-utils'

vi.mock('frappe-ui', () => ({
	Button: {
		emits: ['click'],
		template: `<button @click="$emit('click')"><slot name="icon" /><slot /></button>`,
	},
	createResource: () => ({ data: { title: 'The basics' } }),
}))
vi.mock('@/components/Quiz.vue', () => ({
	default: {
		name: 'Quiz',
		props: ['quizName', 'inWindow', 'isEmbeddedInLesson', 'opensNextLesson'],
		emits: ['done'],
		template: '<div class="the-quiz" />',
	},
}))
vi.mock('@/utils/login', () => ({ redirectToLogin: vi.fn() }))

import QuizBlock from '@/components/QuizBlock.vue'
import { lessonNav } from '@/utils/lessonNav'
import { lessonQuizzes } from '@/utils/lessonQuizzes'

const go = vi.fn()
let blocks: VueWrapper<any>[] = []

const open = async (quiz = 'quiz-a') => {
	const block = mount(QuizBlock, {
		props: { quiz },
		attachTo: document.body,
		global: {
			provide: { $user: { data: { name: 'learner@example.com' } } },
			mocks: { __: (s: string) => s },
			stubs: { teleport: true },
		},
	})
	blocks.push(block)
	await block
		.findAll('button')
		.find((b) => b.text() === 'Take the quiz')!
		.trigger('click')
	await flushPromises()
	return block
}
const quizOf = (block: VueWrapper<any>) => block.findComponent({ name: 'Quiz' })

beforeEach(() => {
	go.mockClear()
	lessonQuizzes.entries.length = 0
	Object.assign(lessonNav, { hasNext: true, nextLocked: false, go })
})
afterEach(() => {
	blocks.forEach((block) => block.unmount())
	blocks = []
})

describe('the window of a quiz once it is passed', () => {
	it('closes and opens the next lesson', async () => {
		const block = await open()
		expect(quizOf(block).props('opensNextLesson')).toBe(true)

		quizOf(block).vm.$emit('done')
		await flushPromises()

		expect(quizOf(block).exists()).toBe(false)
		expect(document.body.style.overflow).toBe('')
		expect(go).toHaveBeenCalledExactlyOnceWith('next')
	})

	it.each([
		['the lesson is the last one', { hasNext: false }],
		['the next lesson is still locked', { nextLocked: true }],
	])('only closes when %s', async (_case, nav) => {
		Object.assign(lessonNav, nav)
		const block = await open()
		expect(quizOf(block).props('opensNextLesson')).toBe(false)

		quizOf(block).vm.$emit('done')
		await flushPromises()

		expect(quizOf(block).exists()).toBe(false)
		expect(go).not.toHaveBeenCalled()
	})

	it('follows the page when the next lesson unlocks under the result', async () => {
		lessonNav.nextLocked = true
		const block = await open()
		lessonNav.nextLocked = false
		await flushPromises()

		expect(quizOf(block).props('opensNextLesson')).toBe(true)
	})

	it('stays in the lesson while another quiz of it follows', async () => {
		const first = await open('quiz-a')
		const second = await open('quiz-b')

		expect(quizOf(first).props('opensNextLesson')).toBe(false)
		expect(quizOf(second).props('opensNextLesson')).toBe(true)
	})
})
