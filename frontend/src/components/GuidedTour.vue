<!-- //// Neoffice — added file (no upstream equivalent).
//// The player of a guided tour in a lesson (see utils/guidedTour.ts): a page of the school in a frame as wide as the text, at the
//// height it asks for. A school without that page shows nothing here. The player says which steps were played to their end; a
//// learner who jumped over some reads which ones remain, since the lesson waits for the whole tour when the school asks for
//// videos to be watched to their end.
//// At the merge: kept whole. -->
<template>
	<div v-if="address" class="not-prose my-6">
		<iframe
			ref="frame"
			:src="safeUrl(address)"
			:title="__('Guided tour')"
			class="neo-guided-tour block w-full rounded-6"
			:style="
				height ? { height: `${height}px`, aspectRatio: 'auto' } : undefined
			"
			allow="autoplay; fullscreen"
			allowfullscreen
		></iframe>
		<p v-if="remaining" role="status" class="mt-2 text-p-sm text-ink-gray-7">
			{{ __('Steps still to watch: {0}').format(remaining) }}
		</p>
	</div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useSettings } from '@/stores/settings'
import { safeUrl } from '@/utils/safeUrl'
import {
	formatSteps,
	jumpedSteps,
	registerGuidedTour,
	tourAddress,
	unregisterGuidedTour,
	type GuidedTour,
} from '@/utils/guidedTour'

const props = defineProps<{ name: string }>()

// A player that has said nothing after this long will not: the lesson must not wait for it for ever.
const SILENT_AFTER = 20000

const page = document.documentElement
const theme = (): string =>
	page.getAttribute('data-theme') === 'dark' ? 'dark' : 'light'
// As the page is now: a later change of theme goes to the player as a message, the film must not start again.
const look = { lang: page.lang.slice(0, 2) || 'en', theme: theme() }
const school = useSettings()
const address = computed(() =>
	tourAddress(school.settings?.data?.guided_tour_player, props.name, look)
)

const frame = ref<HTMLIFrameElement | null>(null)
const height = ref(0)
const tour = ref<GuidedTour | null>(null)
const remaining = computed(() =>
	tour.value ? formatSteps(jumpedSteps(tour.value)) : ''
)

const onMessage = (event: MessageEvent): void => {
	if (!tour.value || !frame.value || event.source !== frame.value.contentWindow)
		return
	if (event.origin !== window.location.origin) return
	const data = event.data
	if (!data || typeof data !== 'object') return
	const state = tour.value
	if (data.type === 'neoffice-tour-size') {
		height.value = Number(data.height) || height.value
	} else if (data.type === 'neoffice-tour-ready') {
		clearTimeout(silence)
		state.failed = false
		state.ends = (Array.isArray(data.ends) ? data.ends : []).map(Number)
	} else if (data.type === 'neoffice-tour-step') {
		state.reached = Math.max(state.reached, Number(data.step) || 0)
	} else if (data.type === 'neoffice-tour-seen') {
		const step = Number(data.step)
		if (step && !state.seen.includes(step)) state.seen.push(step)
	} else if (data.type === 'neoffice-tour-end') {
		state.reached = state.ends.length + 1
	} else if (data.type === 'neoffice-tour-error') {
		clearTimeout(silence)
		state.failed = true
	}
}

let silence: ReturnType<typeof setTimeout> | undefined
const themed = new MutationObserver(() =>
	frame.value?.contentWindow?.postMessage(
		{ type: 'neoffice-tour-theme', theme: theme() },
		window.location.origin
	)
)

// The settings of the school may come after the lesson.
watch(
	address,
	(known) => {
		if (!known || tour.value) return
		tour.value = registerGuidedTour(props.name)
		window.addEventListener('message', onMessage)
		themed.observe(page, { attributes: true, attributeFilter: ['data-theme'] })
		silence = setTimeout(() => {
			if (tour.value && !tour.value.ends.length) tour.value.failed = true
		}, SILENT_AFTER)
	},
	{ immediate: true }
)

onBeforeUnmount(() => {
	clearTimeout(silence)
	themed.disconnect()
	window.removeEventListener('message', onMessage)
	if (tour.value) unregisterGuidedTour(tour.value)
})
</script>

<style scoped>
/* The room of the film and of its bar, until the player says its height. */
.neo-guided-tour {
	border: 0;
	aspect-ratio: 16 / 11;
}
</style>
