//// Neoffice — added file (no upstream equivalent)
// A lesson written in Markdown (`body`) that is opened in the editor and saved must read the same for the learner
// (neoffice-maintenance#1404). The lesson goes through the real chain: conversion, EditorJS in edit mode, save, the sanitizer,
// EditorJS in read-only mode; the page of the learner before (LessonContent.vue) and after are then read and compared.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import EditorJS from '@editorjs/editorjs'
import { convertBodyToBlocks } from '@/utils/lessonMacros'
import { readLesson } from './helpers/lessonReading'

window.matchMedia ??= (() => ({
	matches: false,
	addEventListener: () => {},
	removeEventListener: () => {},
})) as unknown as typeof window.matchMedia

// No dictionary to fetch from a server here.
window.translatedMessages = {}

// A video asks the settings which services are allowed (utils/embeds/config.ts).
vi.mock('@/stores/settings', () => ({ useSettings: () => ({ settings: { data: {}, loading: false } }) }))
vi.mock('@/stores/user', () => ({ usersStore: () => ({ userResource: {} }) }))
vi.mock('@/components/QuizBlock.vue', async () => {
	const { h } = await import('vue')
	return { default: { props: ['quiz'], render: (self: { quiz: string }) => h('div', { 'data-quiz': self.quiz }) } }
})
vi.mock('@/components/VideoBlock.vue', async () => {
	const { h } = await import('vue')
	return { default: { props: ['file'], render: (self: { file: string }) => h('div', { 'data-film': self.file }) } }
})
vi.mock('@/components/InstanceLink.vue', async () => {
	const { h } = await import('vue')
	return {
		default: {
			props: ['path', 'label'],
			render: (self: { path: string; label: string }) => h('p', [h('a', { href: self.path }, self.label)]),
		},
	}
})

vi.mock('@/components/GuidedTour.vue', async () => {
	const { h } = await import('vue')
	return { default: { props: ['name'], render: (self: { name: string }) => h('p', [h('a', { href: self.name }, 'tour')]) } }
})

const { getEditorTools, sanitizeEditorJs } = await import('@/utils')
const { default: LessonContent } = await import('@/components/LessonContent.vue')

const editors: EditorJS[] = []

async function openEditor(data: { blocks: unknown[] }, readOnly: boolean) {
	const holder = document.createElement('div')
	document.body.appendChild(holder)
	const editor = new EditorJS({
		holder,
		readOnly,
		defaultBlock: 'markdown',
		tools: getEditorTools() as never,
		data: data as never,
	})
	editors.push(editor)
	await editor.isReady
	return { editor, holder }
}

// A click in the menu of the first block.
async function chooseInMenu(editor: EditorJS, label: string) {
	editor.caret.setToBlock(0)
	editor.toolbar.toggleBlockSettings(true)
	await new Promise((resolve) => setTimeout(resolve, 50))
	Array.from(document.querySelectorAll<HTMLElement>('.ce-popover-item'))
		.find((item) => item.textContent?.trim() === label)!
		.click()
}

const readBody = (body: string): string[] =>
	readLesson(mount(LessonContent, { props: { content: body }, attachTo: document.body }).element.parentElement!)

async function openAndSave(body: string) {
	const { editor } = await openEditor({ blocks: convertBodyToBlocks({ body }) }, false)
	const saved = JSON.stringify(await editor.save())
	const { holder } = await openEditor(sanitizeEditorJs(JSON.parse(saved)), true)
	return { saved: JSON.parse(saved), reading: readLesson(holder.querySelector('.codex-editor__redactor')!) }
}

afterEach(() => {
	editors.splice(0).forEach((editor) => editor.destroy())
	document.body.innerHTML = ''
})

const lessons: Record<string, string> = {
	'marks and links': 'Open **Sales**, then *New* and `F5`, or [the manual](https://example.com/manual?a=1&b=2).',
	'a bare address': 'See https://example.com/help for more.',
	'headings': '# One\n\n## Two **bold**\n\n### Three',
	'a heading glued to its text': '## Title\nThe text under it.',
	'a paragraph on several lines': 'First line\nsecond line  \nthird line after a break',
	'a bulleted list': 'Before:\n\n- **one**\n- two [link](/app/item)\n- three',
	'a numbered list': '1. first\n2. second',
	'a list whose items run over two lines': '- one that\n  goes on\n- two',
	'steps that resume after a capture': '1. first\n2. second\n\n![Capture](/files/a.png)\n\n3. third\n4. fourth',
	'a list inside a list': '- one\n  - inner\n  - other\n- two',
	'a numbered list inside a list': '1. one\n   1. inner\n   2. other\n2. two',
	'bullets inside a numbered list': '1. one\n   - inner\n2. two',
	'a list of loose items': '- one\n \n- two',
	'a table': '| Name | Price |\n| --- | --- |\n| **Screw** | 2.50 |\n| Nut | 1 |',
	'a table with aligned columns': '| Name | Price |\n| --- | ---: |\n| Screw | 2.50 |',
	'an image with its description': '![The list of items](/files/list.png)',
	'an image without description': '![](/files/list.png)',
	'an image between two lines of text': 'Before\n![Capture](/files/a.png)\nafter',
	'an image with a size': '<img class="img-md" src="/files/list.png" alt="The list">',
	'a private image': '<img class="img-sm" src="/private/files/menu.png?fid=1&v=2" alt="A > B">',
	'a capture beside its steps':
		'<div class="neo-side">\n<img class="img-sm" src="/files/menu.png" alt="Menu">\n<ol start="3"><li>Open <strong>Sales</strong></li><li>Click</li></ol>\n</div>',
	'a quotation': '> **Good to know**: the price is without tax.\n> A second line.',
	'a block of code': '```python\nif a < b:\n    print("x")\n```',
	'a rule': 'Above\n\n---\n\nBelow',
	'free HTML': '<details><summary>More</summary>Hidden text</details>',
	'marks the editor has no tool for': 'H<sub>2</sub>O and 10 m<sup>2</sup>, <mark>important</mark>',
	'a break in a heading': '## One<br>two',
	'signs and accents': 'Prix < 100 & > 50 : « été » \\*not bold\\* &copy; a\\_b',
	'text that looks like HTML': 'Write `<img class="img-md">` in the lesson',
	'three empty lines': 'One\n\n\n\nTwo',
	'a quiz, a film and a YouTube video':
		'Watch:\n\n{{ Video("/files/film.mp4") }}\n\n{{ YouTubeVideo("abc123") }}\n\n{{ Quiz("quiz-1") }}\n\nEnd.',
	'a link to the learner\'s own Neoffice': '{{ InstanceLink("/app/item/new", "Create an item") }}',
	'a guided tour': 'Watch:\n\n{{ GuidedTour("make-a-quotation") }}\n\nEnd.',
	'braces that are not a macro': 'Write {{ customer_name }} in the letter',
	'instructions with a backslash': 'Folder C:\\users\\u003cb and \\\\server',
}

describe('a Markdown lesson opened in the editor and saved reads the same', () => {
	it.each(Object.entries(lessons))('%s', async (_name, body) => {
		const before = readBody(body)
		const { reading } = await openAndSave(body)
		expect(before.length).toBeGreaterThan(0)
		expect(reading).toEqual(before)
	})
})

describe('what the blocks cannot hold keeps its source', () => {
	it('writes the source without a sign the sanitizers rewrite, and with its addresses in clear', async () => {
		const { saved } = await openAndSave(lessons['a private image'])
		const { type, data } = saved.blocks[0]
		expect(type).toBe('lessonSource')
		expect(data.source).not.toMatch(/[<>]/)
		// The server finds the files of a lesson by their address in the stored text.
		expect(data.source).toContain('src="/private/files/menu.png?fid=1&v=2"')
	})

	it('is one block of its own: the text around it stays editable', async () => {
		const { saved } = await openAndSave('Before\n\n> quote\n\nAfter')
		expect(saved.blocks.map((block: { type: string }) => block.type)).toEqual(['paragraph', 'lessonSource', 'paragraph'])
	})

	it('can be changed from the menu of the block, and is dropped when it is emptied', async () => {
		const { editor, holder } = await openEditor({ blocks: convertBodyToBlocks({ body: '> quote' }) }, false)
		await chooseInMenu(editor, 'Edit')
		const field = holder.querySelector('textarea')!
		expect(field.value).toBe('> quote')
		field.value = '> another <b>quote</b>'
		field.dispatchEvent(new Event('blur'))
		expect(holder.querySelector('blockquote')?.textContent?.trim()).toBe('another quote')
		expect((await editor.save()).blocks).toHaveLength(1)

		await chooseInMenu(editor, 'Edit')
		const again = holder.querySelector('textarea')!
		expect(again.value).toBe('> another <b>quote</b>')
		again.value = ' '
		again.dispatchEvent(new Event('blur'))
		const log = vi.spyOn(console, 'log').mockImplementation(() => {}) // the editor says which block it drops
		expect((await editor.save()).blocks).toHaveLength(0)
		expect(log).toHaveBeenCalledWith(expect.stringContaining('«lessonSource» skipped'))
	})
})

describe('a numbered list keeps its first number', () => {
	it('when it is saved, and not once it has become a bulleted one', async () => {
		const { editor, holder } = await openEditor({ blocks: convertBodyToBlocks({ body: '4. four\n5. five' }) }, false)
		expect((await editor.save()).blocks[0].data).toMatchObject({ style: 'ordered', start: 4 })
		expect(readLesson(holder)).toContain('4. four')

		await chooseInMenu(editor, 'Unordered')
		expect((await editor.save()).blocks[0].data).not.toHaveProperty('start')
	})
})
