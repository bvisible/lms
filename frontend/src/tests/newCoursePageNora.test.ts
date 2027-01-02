//// Neoffice — added file (no upstream equivalent): « Write with Nora » on the page of a new course (neoffice-maintenance#4362).
//// Upstream 16.9 replaced the form of a new course by this page; the three tests of the band came here from newCourseForm.test.ts.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { computed, defineComponent, h } from 'vue'
import { createMemoryHistory, createRouter, RouterView } from 'vue-router'

const state = vi.hoisted(() => ({ aiReady: false, canCreate: true }))

vi.mock('frappe-ui', () => ({
	Button: {
		inheritAttrs: false,
		template: `<button v-bind="$attrs">{{ $attrs.label }}</button>`,
	},
	FileUploadHandler: class {},
	toast: { success: vi.fn(), error: vi.fn(), warning: vi.fn() },
	usePageMeta: vi.fn(),
}))
vi.mock('@/utils', () => ({ canCreateCourse: () => state.canCreate }))
vi.mock('@/utils/aiCourse', () => ({ MATERIAL_TYPES: ['.pdf'] }))
vi.mock('@/utils/uploadErrorMessage', () => ({ uploadErrorMessage: String }))
vi.mock('@/stores/settings', () => ({
	useSettings: () => ({ settings: { data: {} } }),
}))
vi.mock('@/composables/useAiReady', () => ({
	useAiReady: () => computed(() => state.aiReady),
}))
vi.mock('@/composables/useCourseDraft', () => ({
	useCourseDraft: () => ({ resource: { doc: { title: '' } } }),
}))
// The real one draws its slot for a person who may create a course, and for nobody else.
vi.mock('@/components/InlineEdit/DraftPage.vue', () => ({
	default: {
		props: ['canCreate', 'kind', 'form', 'doc'],
		template: `<section data-testid="draft"><slot v-if="canCreate" /></section>`,
	},
}))
vi.mock('@/components/Layouts/pages/PageHeader.vue', () => ({
	default: { props: ['breadcrumbs'], template: '<header />' },
}))
vi.mock('@/components/Courses/NewAICourse.vue', () => ({
	default: { template: '<div data-testid="lumi" />' },
}))
vi.mock('@/pages/Courses/CourseOverview.vue', () => ({
	default: {
		props: ['course'],
		template: '<div data-testid="course-overview" />',
	},
}))

import { toast } from 'frappe-ui'
import NewCoursePage from '@/pages/Courses/NewCoursePage.vue'

const author = {
	name: 'author@example.com',
	has_nora: true,
	user_type: 'System User',
}
const BAND = '[data-testid="nora-course"]'

const openPage = async (user: Record<string, unknown> = author) => {
	const router = createRouter({
		history: createMemoryHistory(),
		routes: [
			{ path: '/courses', name: 'Courses', component: { template: '<div />' } },
			{ path: '/courses/new', name: 'NewCourse', component: NewCoursePage },
		],
	})
	await router.push({ name: 'NewCourse' })
	const wrapper = mount(defineComponent({ render: () => h(RouterView) }), {
		global: {
			plugins: [router],
			provide: { $user: { data: user } },
			mocks: { __: (text: string) => text },
		},
	})
	await flushPromises()
	return { router, wrapper }
}

describe('NewCoursePage with Nora', () => {
	beforeEach(() => {
		Object.assign(state, { aiReady: false, canCreate: true })
		vi.mocked(toast.error).mockReset()
	})

	afterEach(() => {
		delete (window as any).nora
		delete (window as any).NeoCockpit
	})

	it('offers her above the page, to a staff account of a site that has her, and to nobody else', async () => {
		const { wrapper } = await openPage()
		const drawn = wrapper
			.get('[data-testid="draft"]')
			.findAll('[data-testid]')
			.map((node) => node.attributes('data-testid'))
		expect(drawn).toEqual(['nora-course', 'course-overview'])

		const seen = async (user: Record<string, unknown>) =>
			(await openPage(user)).wrapper.find(BAND).exists()
		expect(await seen({ ...author, has_nora: false })).toBe(false)
		expect(await seen({ ...author, user_type: 'Website User' })).toBe(false)
	})

	it('offers her to nobody who may not create a course', async () => {
		state.canCreate = false
		expect((await openPage()).wrapper.find(BAND).exists()).toBe(false)
	})

	it('opens her conversation beside the page, through the door the cockpit brings', async () => {
		const openTalk = vi.fn().mockResolvedValue(true)
		;(window as any).NeoCockpit = {
			openSearchBar: vi.fn(async () => {
				;(window as any).nora = { shell_bar: { openTalk } }
				return true
			}),
		}
		const { router, wrapper } = await openPage()
		await wrapper.get(`${BAND} button`).trigger('click')
		await flushPromises()
		// the band says « or give me a document »: her door is told to ask for it
		expect(openTalk).toHaveBeenCalledExactlyOnceWith(
			'I want to write a course.',
			undefined,
			{ document: true }
		)
		expect(router.currentRoute.value.name).toBe('NewCourse')
		expect(toast.error).not.toHaveBeenCalled()
	})

	it('says so when she does not open', async () => {
		vi.spyOn(globalThis, 'fetch').mockResolvedValue({ ok: false } as Response)
		const warned = vi.spyOn(console, 'warn').mockImplementation(() => {})
		const { wrapper } = await openPage()
		await wrapper.get(`${BAND} button`).trigger('click')
		await flushPromises()
		expect(toast.error).toHaveBeenCalledOnce()
		expect(warned).toHaveBeenCalledOnce()
	})
})
