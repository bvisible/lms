//// Neoffice — added file (no upstream equivalent)
// What a learner reads in a rendered lesson, one line per thing read, whichever of the two pages rendered it: the Markdown
// `body` (LessonContent.vue) or the EditorJS blocks made from it. Two renderings that give the same lines read the same.

const INLINE_TAG: Record<string, string> = {
	B: 'b',
	STRONG: 'b',
	I: 'i',
	EM: 'i',
	U: 'u',
	S: 's',
	DEL: 's',
	CODE: 'code',
	MARK: 'mark',
	SUP: 'sup',
	SUB: 'sub',
}

const squeeze = (text: string): string => text.replace(/\s+/g, ' ')

const image = (img: Element): string =>
	`[img ${img.className} "${img.getAttribute('alt') ?? ''}" ${img.getAttribute('src')}]`

// The text of a line with its marks, its links and the images inside it.
function inline(node: Node, skip?: (el: Element) => boolean): string {
	let out = ''
	for (const child of Array.from(node.childNodes)) {
		if (child.nodeType === Node.TEXT_NODE) out += squeeze(child.textContent ?? '')
		if (!(child instanceof Element) || skip?.(child)) continue
		const inner = inline(child, skip)
		if (child.tagName === 'BR') out += '<br>'
		else if (child.tagName === 'IMG') out += image(child)
		else if (child.tagName === 'A') out += `<a ${child.getAttribute('href')}>${inner}</a>`
		else if (INLINE_TAG[child.tagName]) out += `<${INLINE_TAG[child.tagName]}>${inner}</${INLINE_TAG[child.tagName]}>`
		else out += inner
	}
	// A space beside a line break is not shown.
	return out.replace(/ *<br> */g, '<br>')
}

const isList = (el: Element): boolean => el.tagName === 'UL' || el.tagName === 'OL'

// An EditorJS list numbers its items with a CSS counter, a Markdown one with `start`.
function firstNumber(list: Element): number {
	const reset = (list as HTMLElement).style.counterReset.match(/^item (-?\d+)$/)
	if (reset) return Number(reset[1]) + 1
	return Number(list.getAttribute('start') ?? 1)
}

function readList(list: Element, depth = 0): string[] {
	const ordered = list.classList.contains('cdx-nested-list')
		? list.classList.contains('cdx-nested-list--ordered')
		: list.tagName === 'OL'
	const first = firstNumber(list)
	return Array.from(list.querySelectorAll(':scope > li')).flatMap((li, index) => {
		const mark = ordered ? `${first + index}.` : '•'
		const nested = Array.from(li.querySelectorAll('ul, ol')).filter(
			(el) => el.parentElement?.closest('li') === li
		)
		return [
			`${'  '.repeat(depth)}${mark} ${inline(li, isList).trim()}`,
			...nested.flatMap((el) => readList(el, depth + 1)),
		]
	})
}

function readTable(table: Element): string[] {
	const native = table.classList.contains('tc-table')
	const rows = Array.from(table.querySelectorAll(native ? '.tc-row' : 'tr'))
	return rows.map((row, index) => {
		const heading = native
			? index === 0 && table.classList.contains('tc-table--heading')
			: row.querySelector('th') !== null
		const cells = Array.from(row.querySelectorAll(native ? '.tc-cell' : 'th, td'))
		return `${heading ? 'head' : 'row'} | ${cells
			.map((cell) => {
				const align = (cell as HTMLElement).style?.textAlign
				return inline(cell).trim() + (align ? ` (${align})` : '')
			})
			.join(' | ')}`
	})
}

export function readLesson(root: Element): string[] {
	const lines: string[] = []
	const visit = (node: Node): void => {
		if (node.nodeType === Node.TEXT_NODE) {
			const text = squeeze(node.textContent ?? '').trim()
			if (text) lines.push(`text: ${text}`)
			return
		}
		if (!(node instanceof HTMLElement)) return
		// The menus of the table block, hidden until its handles are used.
		if (node.classList.contains('tc-popover')) return
		const embed =
			node.getAttribute('data-plyr-embed-id') ??
			(node.classList.contains('video-player') ? node.getAttribute('src') : null)
		if (node.dataset.quiz) lines.push(`quiz ${node.dataset.quiz}`)
		else if (node.dataset.film) lines.push(`film ${node.dataset.film}`)
		else if (node.tagName === 'VIDEO')
			lines.push(`film ${node.querySelector('source')?.getAttribute('src') ?? node.getAttribute('src')}`)
		else if (embed !== null) lines.push(`youtube ${embed.split('/').pop()}`)
		else if (/^H[1-6]$/.test(node.tagName)) lines.push(`${node.tagName}: ${inline(node).trim()}`)
		else if (isList(node)) lines.push(...readList(node))
		else if (node.tagName === 'TABLE' || node.classList.contains('tc-table')) lines.push(...readTable(node))
		else if (node.tagName === 'IMG') lines.push(image(node))
		else if (node.tagName === 'P' || node.classList.contains('ce-paragraph')) {
			const text = inline(node).trim()
			if (text) lines.push(text)
		} else if (node.tagName === 'BLOCKQUOTE' || node.classList.contains('neo-side')) {
			const name = node.className || 'quote'
			lines.push(`<${name}>`)
			node.childNodes.forEach(visit)
			lines.push(`</${name}>`)
		} else if (INLINE_TAG[node.tagName] || node.tagName === 'A') lines.push(`text: ${inline(node.parentNode!).trim()}`)
		else node.childNodes.forEach(visit)
	}
	visit(root)
	return lines
}
