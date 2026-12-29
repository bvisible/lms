//// Neoffice — added file (no upstream equivalent)
// The Markdown of a lesson (`body`), read in one place for the page of the learner (LessonContent.vue) and for the editor
// (lessonMacros.ts). Upstream reads it twice, in two ways: the editor cut it line by line into plain paragraphs, so a lesson opened
// then saved lost its lists, its tables, its links and its images (neoffice-maintenance#1404).
// The rule here: a piece of Markdown becomes editable blocks only when these blocks hold ALL of it; otherwise it is kept as it is
// written, in one `lessonSource` block (utils/lessonSource.ts), which the page of the learner renders exactly as before.

// @ts-expect-error markdown-it ships no type declarations
import MarkdownIt from 'markdown-it'
import { escapeHTML } from '@/utils/format'
// @ts-ignore utils/markdownParser.js has no type declarations
import { Markdown } from '@/utils/markdownParser'

export interface EditorBlock {
	type: string
	data: Record<string, any>
}

interface ListItem {
	content: string
	items: ListItem[]
}

const markdown = new MarkdownIt({
	html: true,
	linkify: true,
})

export const renderMarkdown = (source: string): string => markdown.render(source)

// The page of the learner renders each of these pieces on its own.
export const splitLessonBody = (body?: string | null): string[] =>
	body?.split('\n\n') ?? []

// Both sanitizers (sanitizeEditorJs here, sanitize_html on the server) rewrite any stored text that holds `<` or `>`, which would
// turn the quote `> text` into `&gt; text`. The source is stored without these signs, and its file addresses stay readable: the
// server looks for them in the stored text.
export const packSource = (source: string): string =>
	source.replace(/[<>\\]/g, (sign) => `\\u00${sign.charCodeAt(0).toString(16)}`)

export const unpackSource = (packed: string): string =>
	packed.replace(/\\u00([0-9a-f]{2})/g, (_, code) => String.fromCharCode(parseInt(code, 16)))

export const sourceBlock = (source: string): EditorBlock => ({
	type: 'lessonSource',
	data: { source: packSource(source) },
})

export function markdownToBlocks(source: string): EditorBlock[] {
	if (!source.trim()) return []
	// A line break of the source is a space on the page; the editor would show it as a line break inside a list.
	const html = renderMarkdown(source)
		.trim()
		.replace(/<br>[ \t]*\n[ \t\n]*/g, '<br>')
		.replace(/[ \t]*\n[ \t\n]*/g, ' ')
	const blocks: EditorBlock[] = Markdown.prototype._parsePastedHTMLToBlocks(html)
	const held = blocks.map(blockToHTML).join('').replace(NOT_SAVED, '')
	return held && normalize(held) === normalize(html) ? blocks : [sourceBlock(source)]
}

// Kept by the reader of pasted HTML, but stripped by EditorJS on save: the editor has no tool for them.
const NOT_SAVED = /<\/?(?:mark|sup|sub)>/g

// What the editor will still hold of a block once it has saved it. '' for a block that is not worth comparing.
function blockToHTML({ type, data }: EditorBlock): string {
	if (type === 'paragraph') return `<p>${data.text}</p>`
	// A heading of the editor is one line (utils/heading.ts).
	if (type === 'header') return `<h${data.level}>${data.text.replace(/<br>/g, ' ')}</h${data.level}>`
	if (type === 'list') {
		const tag = data.style === 'ordered' ? 'ol' : 'ul'
		return listToHTML(data.items, tag, data.start)
	}
	if (type === 'table')
		return `<table>${data.content
			.map((row: string[], index: number) => {
				const tag = data.withHeadings && index === 0 ? 'th' : 'td'
				return `<tr>${row.map((cell) => `<${tag}>${cell}</${tag}>`).join('')}</tr>`
			})
			.join('')}</table>`
	return ''
}

function listToHTML(items: ListItem[], tag: string, start?: number): string {
	// The editor numbers a list inside a numbered one « 1.1 », which the page does not: such a list is not held.
	const nested = (item: ListItem): string => {
		if (!item.items.length) return ''
		return tag === 'ul' ? listToHTML(item.items, tag) : '<!-- numbered otherwise -->'
	}
	const attribute = start ? ` start="${start}"` : ''
	return `<${tag}${attribute}>${items.map((item) => `<li>${item.content}${nested(item)}</li>`).join('')}</${tag}>`
}

const SAME_TAG: Record<string, string> = { strong: 'b', em: 'i', del: 's', strike: 's' }
const BLOCK_EDGE = / *(<\/?(?:p|h[1-6]|ul|ol|li|table|tr|th|td)\b[^>]*>) */g

/** Two texts of HTML that show the same thing give the same string; whatever the blocks cannot hold makes it differ. */
function normalize(html: string): string {
	const { body } = new DOMParser().parseFromString(html, 'text/html')
	return Array.from(body.childNodes).map(normalizeNode).join('').replace(BLOCK_EDGE, '$1').trim()
}

function normalizeNode(node: Node): string {
	if (node.nodeType === Node.TEXT_NODE)
		return escapeHTML((node.textContent ?? '').replace(/[ \t\n]+/g, ' '))
	if (!(node instanceof Element)) return `<!--${node.textContent}-->`

	const inner = Array.from(node.childNodes).map(normalizeNode).join('')
	const name = node.tagName.toLowerCase()
	const tag = SAME_TAG[name] ?? name
	if (tag === 'thead' || tag === 'tbody') return inner
	const attributes = Array.from(node.attributes)
		.filter(({ name, value }) => !(tag === 'code' && name === 'class' && value === 'inline-code'))
		.map(({ name, value }) => ` ${name}="${escapeHTML(value)}"`)
		.sort()
		.join('')
	return `<${tag}${attributes}>${inner}</${tag}>`
}
