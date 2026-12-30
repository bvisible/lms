//// Neoffice — added file (no upstream equivalent): the way of this app to Nora (utils/neoNora.ts, neoffice-maintenance#4362).
//// On a phone the layout mounts no cockpit, which brings her door on a wide screen: « Write with Nora » closed the window and
//// said she could not open, at every press.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { openNora } from '@/utils/neoNora'

const files = (css: string[], js: string[]) =>
	vi.fn(async () => ({ ok: true, json: async () => ({ message: { css, js } }) }))

const added: string[] = []
const openTalk = vi.fn()

beforeEach(() => {
	added.length = 0
	openTalk.mockReset().mockResolvedValue(true)
	vi.spyOn(console, 'warn').mockImplementation(() => {})
	// a file put on the page is loaded, and nora's own brings the door
	vi.spyOn(document.head, 'appendChild').mockImplementation(((
		element: HTMLElement
	) => {
		const url = element.getAttribute('src') || element.getAttribute('href') || ''
		added.push(url)
		if (url.includes('nora_shell_bar.js'))
			(window as any).nora = { shell_bar: { openTalk } }
		element.onload?.(new Event('load'))
		return element
	}) as any)
})

afterEach(() => {
	vi.restoreAllMocks()
	vi.unstubAllGlobals()
	delete (window as any).nora
	delete (window as any).NeoCockpit
})

describe('Nora from a page of the LMS', () => {
	it('opens on a phone, where no cockpit brings her door', async () => {
		vi.stubGlobal(
			'fetch',
			files(
				['/assets/nora/css/nora_shell_bar.css?v=1'],
				['/assets/nora/js/nora_shell_bar.js?v=12']
			)
		)
		expect(await openNora('I want to write a course.', { document: true })).toBe(
			true
		)
		expect(added).toEqual([
			'/assets/nora/css/nora_shell_bar.css?v=1',
			'/assets/nora/js/nora_shell_bar.js?v=12',
		])
		expect(openTalk).toHaveBeenCalledExactlyOnceWith(
			'I want to write a course.',
			undefined,
			{ document: true }
		)
	})

	it('fetches nothing when the cockpit brought the door', async () => {
		const fetched = files([], [])
		vi.stubGlobal('fetch', fetched)
		;(window as any).NeoCockpit = {
			openSearchBar: async () => {
				;(window as any).nora = { shell_bar: { openTalk } }
			},
		}
		expect(await openNora('Hello')).toBe(true)
		expect(fetched).not.toHaveBeenCalled()
	})

	it("loads no file that is not nora's, and says she did not open", async () => {
		for (const url of [
			'https://elsewhere.example/nora_shell_bar.js',
			'/assets/nora/../lms/x.js',
		]) {
			vi.stubGlobal('fetch', files([], [url]))
			expect(await openNora('Hello')).toBe(false)
		}
		expect(added).toEqual([])
	})
})
