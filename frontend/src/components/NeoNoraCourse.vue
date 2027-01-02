<!-- //// Neoffice — added file (no upstream equivalent): « Nora first », the band above the fields of a new course
//// (neoffice-maintenance#4362). It is Nora's place in a window (design system §6.18): the sand, for information, so
//// its colours are the values of tokens/dialog.css (--dlg-nora-quiet-*), light and dark. Shown to a staff account of
//// a site that has Nora: she answers no portal account. Her icon is the orb of the design system, moving, or still
//// when motion is reduced. -->
<template>
	<div
		v-if="shown"
		data-testid="nora-course"
		class="nora-course flex flex-wrap items-center gap-x-4 gap-y-3 rounded-[14px] border px-4 py-3.5"
	>
		<span
			class="inline-flex size-7 shrink-0 items-center justify-center"
			aria-hidden="true"
		>
			<picture v-for="orb in ORBS" :key="orb.moving" :class="orb.shown">
				<source
					media="(prefers-reduced-motion: reduce)"
					:srcset="orb.still"
				/>
				<img :src="safeUrl(orb.moving)" alt="" class="size-7 max-w-none" />
			</picture>
		</span>
		<p class="nora-course-text min-w-0 flex-1 basis-60 text-p-base">
			{{
				__(
					'Tell me what the course is about, or give me a document: I write the lessons and their questions, and you publish it.'
				)
			}}
		</p>
		<Button
			variant="outline"
			:label="__('Write with Nora')"
			@click="emit('open')"
		/>
	</div>
</template>

<script setup lang="ts">
import { Button } from 'frappe-ui'
import { computed, inject } from 'vue'
import { safeUrl } from '@/utils/safeUrl'

const emit = defineEmits<{ open: [] }>()
const user = inject<any>('$user')

const shown = computed(
	() =>
		Boolean(user?.data?.has_nora) && user.data.user_type === 'System User'
)

// Bound, not written in the template: the bundler would take a literal /assets path for a file of this app.
const ORBS = [
	{
		moving: '/assets/nora/images/nora-orb-28.webp',
		still: '/assets/nora/images/nora-orb.svg',
		shown: 'dark:hidden',
	},
	{
		moving: '/assets/nora/images/nora-orb-28-dark.webp',
		still: '/assets/nora/images/nora-orb-dark.svg',
		shown: 'hidden dark:block',
	},
]
</script>

<style scoped>
/* token-exempt-start: Nora's sand in a window of Neoffice (tokens/dialog.css of our design system), its own light and dark pair */
.nora-course {
	border-color: #ece7de;
	background: #f6f3ed;
}
.nora-course-text {
	color: #141414;
}
[data-theme='dark'] .nora-course {
	border-color: #2e2e2e;
	background: #232323;
}
[data-theme='dark'] .nora-course-text {
	color: #fffdf8;
}
/* token-exempt-end */
</style>
