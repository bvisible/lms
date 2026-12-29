//// Neoffice — added file (no upstream equivalent)
// The list block with its first number. The nested-list tool numbers every list from 1 and saves no start, while the steps of a
// lesson go on after a capture (« 1. 2. », the capture, « 3. 4. »): a lesson opened and saved had its steps numbered again
// (neoffice-maintenance#1404). Remove it if the tool learns `start` (EditorJS List 2 has `meta.start`).
// @ts-ignore @editorjs/nested-list ships no usable type declarations
import NestedList from '@editorjs/nested-list'

export class LessonList extends NestedList {
	private start: number

	constructor(options: { data?: { start?: unknown } } & Record<string, unknown>) {
		super(options)
		this.start = Math.trunc(Number(options.data?.start ?? 1))
	}

	render(): HTMLElement {
		const list: HTMLElement = super.render()
		// The numbers are a CSS counter; the bullets of an unordered list do not read it.
		if (this.hasStart()) list.style.counterReset = `item ${this.start - 1}`
		return list
	}

	save(): Record<string, unknown> {
		const data = super.save()
		return data.style === 'ordered' && this.hasStart() ? { ...data, start: this.start } : data
	}

	private hasStart(): boolean {
		return Number.isFinite(this.start) && this.start !== 1
	}
}
