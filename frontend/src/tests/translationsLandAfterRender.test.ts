//// Neoffice — added file (no upstream equivalent)
/**
 * translation.js: on a cold visit the ~3 MB dictionary lands after the first render, and
 * `__()` reads a plain window global, so every label rendered before it stayed in English
 * until something else re-rendered its component (neoffice-maintenance#1250: « Courses »,
 * « New Course », the tabs of the catalogue, while the page title already said « Cours »).
 */
import { describe, expect, it } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { computed, createApp, defineComponent, h, nextTick } from 'vue'

describe('labels rendered before the dictionary lands', () => {
	it('are translated once it lands, in a template, a computed and translationsReady', async () => {
		delete (window as any).translatedMessages
		//// Neoffice — on 16 upstream's loader takes the dictionary from the request index.html starts
		//// (window.lmsTranslations), not from a frappe-ui resource: the test holds that promise and lands it by hand.
		let landDictionary: (data: Record<string, string>) => void = () => {}
		;(window as any).lmsTranslations = new Promise((resolve) => {
			landDictionary = resolve
		})
		const { default: translationPlugin, translationsReady } = await import(
			'@/translation'
		)

		const Page = defineComponent({
			setup() {
				const tab = computed(() => window.__('Published'))
				return { tab }
			},
			render() {
				return h('div', [h('h1', this.__('Courses')), h('span', this.tab)])
			},
		})
		const el = document.createElement('div')
		const app = createApp(Page)
		app.use(translationPlugin)
		app.mount(el)
		expect(el.textContent).toBe('CoursesPublished')
		expect(translationsReady.value).toBe(false)

		landDictionary({ Courses: 'Cours', Published: 'Publié' })
		await flushPromises()
		await nextTick()

		expect(el.textContent).toBe('CoursPublié')
		expect(translationsReady.value).toBe(true) //// Neoffice — what the cockpit menu waits on
		app.unmount()
		delete (window as any).lmsTranslations
	})
})
