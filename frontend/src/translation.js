//// Neoffice — c1d10eb2 « menu en anglais à la première visite d'un visiteur anonyme ».
//// Upstream only sets `window.translatedMessages` and never says when it landed, so any
//// label computed once (a Vue computed, a prop handed to a non-Vue widget — our cockpit
//// menu) froze in English on a cold visit. `translationsReady` is the missing signal.
//// Worth proposing upstream; until then it is ours.
//// On 16 upstream does it too (`messagesVersion` below, read by `__()`); `translationsReady` stays for
//// NeoCockpitLMSSidebar.vue, derived from it.
import { computed, ref } from 'vue'

// Bumped when the messages arrive, so templates that called `__()` re-render.
const messagesVersion = ref(0)

/** True once the translation dictionary has landed. */
export const translationsReady = computed(
	() => messagesVersion.value > 0 || Boolean(window.translatedMessages)
)

// Set on import, so module-scope `__()` calls in later imports don't throw.
window.__ = translate

export default function translationPlugin(app) {
	app.config.globalProperties.__ = translate
	loadTranslations()
}

//// Neoffice — backport of upstream develop 3179f026c (15 October 2026): `__` also takes its values the Desk way,
//// __('{0} students', [n]), and returns a string. The version-15 line's bulk-enrollment screens call it so, while its
//// translate() ignored the list and returned the `{ format }` object: the dialog's count and its Enroll button read "{}".
//// Remove when upstream's version-15 line carries the same change.
//// 16 carries it: the code below is upstream's.
function fill(message, args) {
	return message.replace(/{(\d+)}/g, function (match, number) {
		return typeof args[number] != 'undefined' ? args[number] : match
	})
}

// LMS calls __('Hello {0}').format(name). Frappe's shared UI calls it the
// Desk way, __('Hello {0}', [name]), and needs a string back.
function translate(message, replace) {
	//// Neoffice — read the ref here, so every render and every computed that translates depends on it and runs again
	//// when the dictionary lands. Without it a cold visit kept the labels of the first render in English (« Courses »,
	//// « New Course » under a page already titled « Cours »), neoffice-maintenance#1250. Harmless outside a render.
	//// On 16 upstream reads its own ref here.
	messagesVersion.value
	let translatedMessages = window.translatedMessages || {}
	let translatedMessage = translatedMessages[message] || message

	if (Array.isArray(replace)) return fill(translatedMessage, replace) //// Neoffice — see fill() above

	const hasPlaceholders = /{\d+}/.test(message)
	if (!hasPlaceholders) {
		return translatedMessage
	}
	return {
		format: function (...args) {
			return fill(translatedMessage, args) //// Neoffice — see fill() above
		},
	}
}

let loading = null
// A hung request must not leave the page blank; the app mounts in English and
// picks the messages up when they arrive.
const MOUNT_WAIT_MS = 3000

// Strings built in setup() are translated once, so main.js mounts the app only
// after the messages are in (or MOUNT_WAIT_MS has passed).
export function loadTranslations() {
	if (window.translatedMessages) return Promise.resolve()
	loading ||= waitForTranslations()
	return loading
}

function waitForTranslations() {
	const request = (window.lmsTranslations || fetchTranslations()).then(
		(messages) => {
			window.translatedMessages = messages
			//// Neoffice — c1d10eb2: the other half of `translationsReady` above.
			messagesVersion.value++
		}
	)
	const timeout = new Promise((resolve) => setTimeout(resolve, MOUNT_WAIT_MS))
	return Promise.race([request, timeout])
}

// Fallback when index.html did not start the request (tests, other entries).
function fetchTranslations() {
	const lang = encodeURIComponent(document.documentElement.lang || '')
	return fetch(
		`/api/method/frappe.translate.get_boot_translations?lang=${lang}`,
		{
			credentials: 'same-origin',
			headers: { Accept: 'application/json' },
		}
	)
		.then((response) => (response.ok ? response.json() : {}))
		.then((data) => data.message || {})
		.catch((error) => {
			console.error('Could not load translations', error)
			return {}
		})
}
