//// Neoffice — added file (no upstream equivalent): the way of this app to Nora (neoffice-maintenance#4362).
//// Her door (`nora.shell_bar`) is loaded by the cockpit, the one loader of the bar on a page that is not the desk: this file
//// loads nothing itself. `openSearchBar` brings the door and opens the bar, `openTalk` turns the bar to her conversation.

type Asked = { document?: boolean }
type Door = {
	openTalk?: (
		prompt?: string,
		fallback?: () => void,
		options?: Asked
	) => Promise<boolean> | boolean
}

const door = (): Door | undefined => (window as any).nora?.shell_bar

/** Opens Nora in the answering bar and sends her `prompt`. False when she did not open: the caller says so.
 * `asked.document`: the work can start from a document, and a zone for it comes under her answer. */
export async function openNora(
	prompt: string,
	asked: Asked = {}
): Promise<boolean> {
	try {
		if (!door()) await (window as any).NeoCockpit?.openSearchBar?.()
		return Boolean(await door()?.openTalk?.(prompt, undefined, asked))
	} catch (error) {
		console.warn('[neoffice] Nora did not open', error)
		return false
	}
}
