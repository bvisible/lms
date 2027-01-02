//// Neoffice — added file (no upstream equivalent): whether a model answers on this site.
//// Upstream 16.9 offers its AI (« Lumi ») on every site, and asks whoever runs the training for the key of an outside
//// provider (Gemini, OpenAI, OpenRouter…). Our servers call our own models only, so nothing of it shows until one is
//// set up in Flow: the home page, the new course page and the example course all read this one answer. The course a
//// person writes is unchanged. To be dropped the day every site has a model.
import { computed, watchEffect } from 'vue'
import type { ComputedRef } from 'vue'
import { createResource } from 'frappe-ui'

// One call per page load, shared by the screens that offer the AI.
let status: { data: { ready?: boolean } | null; fetch: () => void } | null = null
// Kept here, not read from the resource: after a refusal it says neither « fetched » nor « loading », and the question would start again for ever.
let asked = false

/** `canBuild`: the server answers the people who build courses, and refuses anybody else. */
export function useAiReady(
	canBuild: () => boolean = () => true
): ComputedRef<boolean> {
	if (!status) status = createResource({ url: 'lms.lms.ai.api.ai_status' })
	const resource = status!
	watchEffect(() => {
		if (asked || !canBuild()) return
		asked = true
		resource.fetch()
	})
	return computed(() => canBuild() && Boolean(resource.data?.ready))
}
