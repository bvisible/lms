//// Neoffice — added file (no upstream equivalent): the way of this app to Nora (neoffice-maintenance#4362).
//// Her door (`nora.shell_bar`) is the one loader of her conversation on a page that is not the desk, and `openTalk` turns it to
//// her. The cockpit brings the door on a wide screen. On a phone the layout of this app mounts no cockpit: the door is fetched
//// here, from the file nora names (nora.api.spa_assets.shell_bar_assets), as the shop's dashboard does.

type Asked = { document?: boolean }
type Door = {
	openTalk?: (
		prompt?: string,
		fallback?: () => void,
		options?: Asked
	) => Promise<boolean> | boolean
}

const door = (): Door | undefined => (window as any).nora?.shell_bar

const DOOR_FILES = '/api/method/nora.api.spa_assets.shell_bar_assets'
// A file nora serves for its own pages, and nothing else: the list is data from a server, never a way to load any script.
const NORA_FILE = /^\/assets\/nora\/[A-Za-z0-9_\-./]+(\?v=\d+)?$/

const load = (tag: 'link' | 'script', url: string): Promise<void> =>
	new Promise((resolve, reject) => {
		const element = document.createElement(tag)
		if (tag === 'link') element.setAttribute('rel', 'stylesheet')
		element.setAttribute(tag === 'link' ? 'href' : 'src', url)
		element.onload = () => resolve()
		element.onerror = () => reject(new Error(`failed: ${url}`))
		document.head.appendChild(element)
	})

async function fetchDoor(): Promise<void> {
	const answer = await fetch(DOOR_FILES, {
		credentials: 'include',
		headers: { Accept: 'application/json' },
	})
	const files = answer.ok ? (await answer.json())?.message : null
	const { css, js } = files ?? {}
	const known = (urls: unknown): urls is string[] =>
		Array.isArray(urls) &&
		urls.every((url) => NORA_FILE.test(String(url)) && !url.includes('..'))
	if (!known(css) || !known(js) || !js.length)
		throw new Error('nora gave no file for her door')
	// a sheet that does not load is not worth her door
	await Promise.allSettled(css.map((url) => load('link', url)))
	for (const url of js) await load('script', url)
}

/** Opens Nora in the answering bar and sends her `prompt`. False when she did not open: the caller says so.
 * `asked.document`: the work can start from a document, and a zone for it comes under her answer. */
export async function openNora(
	prompt: string,
	asked: Asked = {}
): Promise<boolean> {
	try {
		if (!door()) await (window as any).NeoCockpit?.openSearchBar?.()
		if (!door()) await fetchDoor()
		return Boolean(await door()?.openTalk?.(prompt, undefined, asked))
	} catch (error) {
		console.warn('[neoffice] Nora did not open', error)
		return false
	}
}
