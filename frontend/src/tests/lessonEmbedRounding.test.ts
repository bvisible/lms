//// Neoffice — only our test is kept: upstream removed this file for 16 with its other markup tests (the card of every
//// embed, which it also dropped from the lesson). The look of the film is ours, so its test stays.
import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'

vi.mock('@/utils/pdfViewer', () => ({ usesWebkitPdfViewer: () => false }))
vi.mock('@/components/PdfBlock.vue', () => ({
	default: defineComponent({ render: () => h('div', { class: 'pdf-block' }) }),
}))
vi.mock('@/components/QuizBlock.vue', () => ({
	default: defineComponent({ render: () => h('div') }),
}))
vi.mock('@/components/Quiz.vue', () => ({
	default: defineComponent({ render: () => h('div') }),
}))
vi.mock('@/components/Modals/QuizInVideo.vue', () => ({
	default: defineComponent({ render: () => h('div') }),
}))
vi.mock('@/stores/settings', () => ({
	useSettings: () => ({ settings: { data: {} } }),
}))
vi.mock('@/utils/dialogs', () => ({ createDialog: vi.fn() }))
vi.mock('frappe-ui', () => {
	const passthrough = defineComponent({
		setup:
			(_p, { slots }) =>
			() =>
				h('div', slots.default?.()),
	})
	return {
		Button: passthrough,
		Dialog: passthrough,
		Dropdown: passthrough,
		call: vi.fn(),
		createResource: vi.fn(() => ({})),
	}
})

import LessonContent from '@/components/LessonContent.vue'

describe('a film in a lesson', () => {
	//// Neoffice — the film keeps the look validated on 10 October 2026 (LessonContent.vue): no card, 24px above
	//// and below, rounded corners on the film itself. It is proven by the test after this one.
	//// Neoffice — added: the film's own look (see above).
	it('rounds the video itself, with the lesson spacing', () => {
		const wrapper = mount(LessonContent, {
			props: { content: "{{ Video('/files/intro.mp4') }}" },
			global: { mocks: { __: (text: string) => text } },
		})

		const video = wrapper.find('video').element as HTMLVideoElement
		expect(video.style.borderRadius).toBe('10px')
		expect(video.style.marginTop).toBe('24px')
		expect(video.style.marginBottom).toBe('24px')
		wrapper.unmount()
	})
})
