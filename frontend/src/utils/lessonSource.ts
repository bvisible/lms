//// Neoffice — added file (no upstream equivalent)
// The « lesson source » block: a piece of a Markdown lesson that no editable block can hold in full (an image with its size and its
// description, a capture beside its steps, a quotation, free HTML…). It keeps the piece as it is written and shows it with the very
// component of the page of the learner, in the editor as in the lesson (see utils/lessonMarkdown.ts). Its text is changed with
// « Edit » in the menu of the block. It is not offered in the list of blocks to add: only the conversion makes one.
import { createApp } from 'vue'
import type { App } from 'vue'
import type { BlockAPI, TunesMenuConfig } from '@editorjs/editorjs'
import pencilIcon from 'lucide-static/icons/pencil.svg?raw'
import { registerDirectives } from '@/directives'
import { usersStore } from '@/stores/user'
import translationPlugin from '@/translation'
import LessonContent from '@/components/LessonContent.vue'
import { packSource, unpackSource } from '@/utils/lessonMarkdown'

interface SourceData {
	source?: string
}

export class LessonSource {
	static isReadOnlySupported = true
	// Enter goes to the next line of the text field, not to a new block.
	static enableLineBreaks = true

	// The text is stored without a sign the sanitizers rewrite (see packSource): EditorJS has nothing to clean in it.
	static get sanitize() {
		return { source: true }
	}

	private source: string
	private readonly readOnly: boolean
	private readonly block?: BlockAPI
	private wrapper!: HTMLElement
	private app: App | null = null

	constructor({ data, readOnly, block }: { data: SourceData; readOnly: boolean; block?: BlockAPI }) {
		this.source = unpackSource(data.source ?? '')
		this.readOnly = readOnly
		this.block = block
	}

	render(): HTMLElement {
		this.wrapper = document.createElement('div')
		// What Vue draws in here is not a change of the lesson; edit() reports the real ones.
		this.wrapper.dataset.mutationFree = 'true'
		// EditorJS normalizes a block to see whether it is empty, and that removes the empty text nodes Vue finds its way with.
		this.wrapper.normalize = () => undefined
		this.show()
		return this.wrapper
	}

	private show(): void {
		this.app?.unmount()
		const view = document.createElement('div')
		// In the editor the piece is only looked at: a click on a link or an image must not leave the page.
		view.toggleAttribute('inert', !this.readOnly)
		this.app = createApp(LessonContent, { content: this.source })
		registerDirectives(this.app)
		this.app.use(translationPlugin)
		this.app.provide('$user', usersStore().userResource)
		// A piece that fails to render must not blank the whole lesson.
		this.app.config.errorHandler = (err: unknown) => {
			console.error('[lms] lesson source block failed to render', err)
		}
		this.app.mount(view)
		this.wrapper.replaceChildren(view)
	}

	renderSettings(): TunesMenuConfig[] {
		return [
			{
				icon: pencilIcon,
				title: __('Edit'),
				name: 'edit-lesson-source',
				closeOnActivate: true,
				onActivate: () => this.edit(),
			},
		]
	}

	private edit(): void {
		const field = document.createElement('textarea')
		field.className =
			'block w-full rounded-5 border border-outline-gray-2 bg-surface-gray-2 p-3 font-mono text-sm text-ink-gray-8'
		field.setAttribute('aria-label', __('Edit'))
		field.value = this.source
		field.rows = Math.min(20, this.source.split('\n').length + 1)
		field.addEventListener('input', () => {
			this.source = field.value
			this.block?.dispatchChange()
		})
		field.addEventListener(
			'blur',
			() => {
				this.source = field.value
				this.show()
				this.block?.dispatchChange()
			},
			{ once: true }
		)
		this.wrapper.replaceChildren(field)
		field.focus()
	}

	save(): SourceData {
		return { source: packSource(this.source) }
	}

	// An emptied piece is dropped from the lesson.
	validate(data: SourceData): boolean {
		return Boolean(data.source?.trim())
	}

	destroy(): void {
		this.app?.unmount()
	}
}
