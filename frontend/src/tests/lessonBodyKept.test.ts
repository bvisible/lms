//// Neoffice — added file (no upstream equivalent)
// The lesson form with its real editors (neoffice-maintenance#1404): what it writes when a Markdown lesson is opened and saved.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'

window.matchMedia ??= (() => ({
	matches: false,
	addEventListener: () => {},
	removeEventListener: () => {},
})) as unknown as typeof window.matchMedia

// The dictionary is there: a block mounted in the editor does not ask the server for it.
;(window as any).translatedMessages = {}

const resources = vi.hoisted(() => ({ list: [] as any[] }))

vi.mock('frappe-ui', async (importOriginal) => {
	const { reactive } = await import('vue')
	return {
		...(await importOriginal<object>()),
		toast: { success: vi.fn(), error: vi.fn() },
		createResource: (config: any) => {
			const resource: any = reactive({ data: null, loading: false, config, written: null })
			resource.submit = vi.fn((params: any) => {
				resource.written = JSON.parse(JSON.stringify(config.makeParams?.(params) ?? params))
				return Promise.resolve()
			})
			resource.fetch = vi.fn()
			resource.reload = vi.fn()
			resources.list.push(resource)
			return resource
		},
	}
})
// The editor reads which embeds are allowed before it opens (utils/embeds/config.ts).
vi.mock('@/stores/settings', () => ({ useSettings: () => ({ settings: { data: {}, loading: false } }) }))
vi.mock('@/stores/user', () => ({ usersStore: () => ({ userResource: {} }) }))
// It looks for the video players half a second later, when the page of the test is gone.
vi.mock('@/utils/plyr', async (original) => ({ ...(await original<object>()), enablePlyr: async () => [] }))
vi.mock('@/components/QuizBlock.vue', () => ({ default: { render: () => null } }))
vi.mock('@framework/ui/telemetry/index', () => ({ useTelemetry: () => ({ capture: vi.fn() }) }))
vi.mock('@framework/ui/components/Onboarding/index', () => ({
	useOnboarding: () => ({ updateOnboardingStep: vi.fn() }),
}))
vi.mock('@/composables/useKeyboardShortcuts', () => ({
	useKeyboardShortcuts: () => {},
	saveShortcut: (handler: () => void) => ({ key: 's', handler }),
}))

const { default: LessonForm } = await import('@/pages/LessonForm.vue')

const BODY = '## Create an item\n\n1. Open **Stock**\n\n<img class="img-md" src="/files/a.png" alt="Stock">\n\n2. Click *New*'
const NOTES = 'Ask who sells services.\n\nThen show the price list.'

let wrapper: VueWrapper
const settle = async () => {
	for (let i = 0; i < 10; i++) {
		await flushPromises()
		await new Promise((resolve) => setTimeout(resolve, 20))
	}
}

async function openLesson(values: Record<string, unknown> = {}) {
	wrapper = mount(LessonForm, {
		props: { courseName: 'C1', chapterNumber: '1', lessonNumber: '1' },
		global: {
			config: { globalProperties: { __: (text: string) => text } as any },
			provide: { $user: { data: { is_moderator: true, is_instructor: true } } },
		},
		attachTo: document.body,
	})
	const details = resources.list.find((r) => r.config.url === 'lms.lms.utils.get_lesson_creation_details')
	details.data = {
		chapter: { name: 'CH-1' },
		lesson: {
			name: 'LESSON-1',
			title: 'A lesson',
			include_in_preview: 0,
			body: BODY,
			content: null,
			instructor_notes: NOTES,
			instructor_content: null,
			youtube: null,
			quiz_id: null,
			...values,
		},
	}
	details.config.onSuccess(details.data)
	await settle()
}

// Ctrl+S, and what the server is then asked to write.
async function save() {
	await (wrapper.vm as any).saveLesson()
	await settle()
	return resources.list.find((r) => r.config.url === 'frappe.client.set_value').written.fieldname
}

function typeIn(selector: string, text: string) {
	const field = wrapper.element.querySelector(selector) as HTMLElement
	field.dispatchEvent(new KeyboardEvent('keydown', { key: 'a', bubbles: true }))
	field.append(text)
}

// jsdom does not write this property to its attribute, and the editor finds the fields of a block by the attribute.
Object.defineProperty(HTMLElement.prototype, 'contentEditable', {
	configurable: true,
	get() {
		return this.getAttribute('contenteditable') ?? 'inherit'
	},
	set(value) {
		this.setAttribute('contenteditable', value)
	},
})

const FIELD = '.codex-editor [contenteditable="true"]'
const firstField = () =>
	Array.from(wrapper.element.querySelectorAll<HTMLElement>(FIELD)).find((field) => !field.closest('.instructor-notes-editor'))!

// jsdom has no layout: the editor asks where the caret is after a block went.
Range.prototype.getBoundingClientRect ??= () => new DOMRect()

const press = (field: HTMLElement, key: string, keyCode: number, ctrlKey = false) =>
	field.dispatchEvent(new KeyboardEvent('keydown', { key, keyCode, ctrlKey, bubbles: true, cancelable: true }))

// The ways a person empties a lesson.
async function selectAllAndErase() {
	const field = firstField()
	for (let i = 0; i < 3; i++) press(field, 'a', 65, true)
	press(field, 'Backspace', 8)
	await settle()
}
async function eraseTheText() {
	const field = firstField()
	press(field, 'Backspace', 8)
	field.textContent = ''
	await settle()
}
async function deleteInTheMenu() {
	const block = firstField().closest('.ce-block')!
	const editor = block.closest('.codex-editor')!
	block.dispatchEvent(new MouseEvent('mousemove', { bubbles: true }))
	await settle()
	editor.querySelector('.ce-toolbar__settings-btn')!.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }))
	await settle()
	// The menu of a short lesson goes lower than its last line. The second click confirms.
	for (let i = 0; i < 2; i++) {
		const item = editor.querySelector('.ce-popover-item[data-item-name="delete"]')!
		for (const name of ['pointerdown', 'click']) item.dispatchEvent(new MouseEvent(name, { clientY: 500, bubbles: true }))
	}
	await settle()
}

// What the page of the learner takes its text from: the blocks when there are any stored, the Markdown otherwise.
const learnerReads = (written: any): string =>
	written.content ? blocksOf(written).map((block: any) => block.data.text ?? '').join('') : written.body

const bodyEditor = () =>
	(wrapper.findAllComponents({ name: 'BlockEditor' }).find((editor) => !editor.element.closest('.instructor-notes-editor'))!.vm as any).$
		.exposed

const blocksOf = (written: any) => JSON.parse(written.content).blocks
const STORED = JSON.stringify({ blocks: [{ type: 'markdown', data: { text: 'Open the stock' } }, { type: 'markdown', data: { text: 'Click New' } }] })

describe('a Markdown lesson in the lesson form', () => {
	beforeEach(() => resources.list.splice(0))
	afterEach(async () => {
		wrapper.unmount()
		await settle()
		document.body.innerHTML = ''
	})

	it('stays the Markdown it was when it is opened and saved without a change', async () => {
		await openLesson()
		const written = await save()
		expect(written.body).toBe(BODY)
		expect(written.content).toBeFalsy()
		expect(written.instructor_notes).toBe(NOTES)
		expect(written.instructor_content).toBeFalsy()
	})

	it('stays the Markdown it was when only its title changes', async () => {
		await openLesson()
		await wrapper.find('textarea.lesson-title').setValue('Another title')
		const written = await save()
		expect(written.title).toBe('Another title')
		expect(written.content).toBeFalsy()
	})

	it('is written with everything it held once its text changes, and its notes are left alone', async () => {
		await openLesson()
		typeIn('.codex-editor h2', ' quickly')
		const written = await save()
		const blocks = JSON.parse(written.content).blocks
		expect(blocks.map((block: any) => block.type)).toEqual(['header', 'list', 'lessonSource', 'list'])
		expect(blocks[0].data.text).toBe('Create an item quickly')
		expect(blocks[1].data.items[0].content).toBe('Open <b>Stock</b>')
		expect(blocks[3].data.start).toBe(2)
		expect(written.instructor_notes).toBe(NOTES)
		expect(written.instructor_content).toBeFalsy()
	})

	it('writes the text back when a change is undone after it was saved', async () => {
		await openLesson()
		typeIn('.codex-editor h2', ' quickly')
		await save()
		const title = wrapper.element.querySelector('.codex-editor h2') as HTMLElement
		title.textContent = 'Create an item'
		const written = await save()
		expect(JSON.parse(written.content).blocks[0].data.text).toBe('Create an item')
	})

	it('keeps the quiz of the lesson once its text changes', async () => {
		await openLesson({ quiz_id: 'quiz-1' })
		typeIn('.codex-editor h2', ' quickly')
		const written = await save()
		expect(JSON.parse(written.content).blocks.at(-1)).toMatchObject({ type: 'quiz', data: { quiz: 'quiz-1' } })
	})

	it('shows the notes of the instructor in the notes, not the text of the lesson', async () => {
		await openLesson()
		const notes = wrapper.element.querySelector('.instructor-notes-editor')!
		expect(notes.textContent).toContain('Ask who sells services.')
		expect(notes.textContent).not.toContain('Create an item')
	})

	const ONE = 'Only this sentence.'
	const oneBlock = (type: string) => ({ content: JSON.stringify({ blocks: [{ type, data: { text: ONE } }] }) })
	it.each([
		['Markdown, by its text', { body: ONE }, eraseTheText],
		['Markdown, in the menu', { body: ONE }, deleteInTheMenu],
		['Markdown, with the keyboard', {}, selectAllAndErase],
		['a paragraph, by its text', oneBlock('paragraph'), eraseTheText],
		['a block, in the menu', oneBlock('markdown'), deleteInTheMenu],
		['blocks, with the keyboard', { content: STORED }, selectAllAndErase],
	])('is empty for the learner once it is erased (%s)', async (_, values, erase) => {
		await openLesson(values)
		await erase()
		expect(firstField().textContent).toBe('')
		const written = await save()
		expect(learnerReads(written)).toBe('')
		expect(written.title).toBe('A lesson')
		expect(written.instructor_notes).toBe(NOTES)
	})

	it('is saved with what is typed after it was erased, the same words included', async () => {
		await openLesson({ body: ONE })
		await deleteInTheMenu()
		await save()
		press(firstField(), 'O', 79)
		firstField().append(ONE)
		expect(learnerReads(await save())).toBe(ONE)
	})

	it('is kept when its editor gives nothing while it still shows the text', async () => {
		await openLesson({ content: STORED })
		typeIn(FIELD, '')
		bodyEditor().save = async () => ({ blocks: [] })
		await wrapper.find('textarea.lesson-title').setValue('Another title')
		const written = await save()
		expect(written.title).toBe('Another title')
		expect(written.content).toBe(STORED)
	})

	it('writes no text when a lesson that never had one is opened and saved', async () => {
		await openLesson({ body: null, instructor_notes: null })
		typeIn(FIELD, '')
		expect((await save()).content).toBeFalsy()
	})
})
