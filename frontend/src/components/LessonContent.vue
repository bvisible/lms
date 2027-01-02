<template>
	<div
		v-if="youtubeEmbedId(youtube)"
		:key="youtubeEmbedId(youtube)"
		class="not-prose my-5 overflow-hidden rounded-7"
	>
		<div
			class="video-player"
			data-plyr-provider="youtube"
			:data-plyr-embed-id="youtubeEmbedId(youtube)"
		></div>
	</div>
	<!-- Keyed on the block text, not just the index: position N of the outgoing
	     lesson and position N of the incoming one share an index, so Vue reuses
	     the instance and hands a <PdfBlock> a new `file`, which it only reads
	     once, at setup. Including the text forces a fresh instance. -->
	<!-- //// Neoffice — cut by the function the editor uses too (see lessonMarkdown.ts). -->
	<div
		v-for="(block, index) in splitLessonBody(content)"
		:key="`${index}:${block}`"
	>
		<div v-if="block.includes('{{ YouTubeVideo')">
			<div
				v-if="youtubeEmbedId(getId(block))"
				:key="youtubeEmbedId(getId(block))"
				class="not-prose my-5 overflow-hidden rounded-7"
			>
				<div
					class="video-player"
					data-plyr-provider="youtube"
					:data-plyr-embed-id="youtubeEmbedId(getId(block))"
				></div>
			</div>
		</div>
		<div v-else-if="block.includes('{{ Quiz')">
			<Quiz :quiz="getId(block)" />
		</div>
		<!-- //// Neoffice — 36c69d63 / a789500f: the `{{ SecureVideo("…") }}` branch. Upstream
		//// only knows YouTube, a raw <video> and Plyr, all of them fed a URL anyone can
		//// fetch — unusable for a paid course. This branch hands the media id to
		//// SecureVideo.vue, which trades it for a short-lived signed Infomaniak link.
		//// It must stay ABOVE the `{{ Video` branch: `block.includes('{{ Video')` is a
		//// substring test and would swallow `{{ SecureVideo`. -->
		<div v-else-if="block.includes('{{ SecureVideo')">
			<SecureVideo
				:media="getId(block)"
				:lesson="lessonName"
				:startAt="watchedSeconds(getId(block))"
				@ended="emit('video-ended')"
			/>
		</div>
		<!-- //// Neoffice — the `{{ InstanceLink("/app/…", "label") }}` branch: a link to the learner's own Neoffice, in a new tab (see InstanceLink.vue
		     and utils/instanceLink.ts). A malformed macro shows nothing rather than its source. -->
		<div v-else-if="block.includes('{{ InstanceLink')">
			<InstanceLink v-if="parseInstanceLink(block)" v-bind="parseInstanceLink(block)" />
		</div>
		<!-- //// Neoffice — the `{{ GuidedTour("…") }}` branch: the film of the software cut in steps and chapters, watched or done, on the one
		     school that has a player for them; nothing elsewhere (see GuidedTour.vue and utils/guidedTour.ts). -->
		<div v-else-if="block.includes('{{ GuidedTour')">
			<GuidedTour v-if="getId(block)" :name="getId(block)" />
		</div>
		<div v-else-if="block.includes('{{ Video')">
			<!-- //// Neoffice — the film has the width of the text above it (the lesson column is centred and capped, see `.neo-lesson-column` in Lesson.vue),
			     with 24px above and below (as the images of the lesson and the clips of the manual) and rounded corners (Daniel, 10 October 2026: "align the two, film and text"). The pop-up
			     (lessonVideoViewer.ts) is what enlarges it. Upstream now wraps the film in a bordered box (`my-5 rounded-7 border`);
			     this branch keeps the look validated on 10 October instead. On 16 upstream drops the border and keeps the box. -->
			<!-- //// Neoffice — the `style` attribute below is that look. -->
			<!-- //// Neoffice — the address is on the <video>, not on a <source> inside it as upstream: Lesson.vue reads `video.src`, which stays
			     empty with a <source>. The record of who watched the film then went out without the film and the server refused it, the
			     film never resumed where the learner stopped, and a film that failed to load raised no `error` on the <video>. Drop at the
			     merge once upstream reads `currentSrc`. -->
			<!-- //// Neoffice — see the block marker above: video src moved -->
			<video
				:ref="guardMacroVideo"
				:src="safeUrl(getId(block))"
				controls
				width="100%"
				class="block w-full"
				controlsList="nodownload"
				oncontextmenu="return false;"
				style="display: block; width: 100%; margin: 24px 0; border-radius: 10px"
			></video>
			<!-- //// Neoffice — see the block marker above: video src moved -->
		</div>
		<div v-else-if="block.includes('{{ PDF')">
			<PdfBlock v-if="inlinePdf" :file="getId(block)" />
			<div v-else class="not-prose my-5 overflow-hidden rounded-7">
				<iframe
					:src="safeUrl(getId(block))"
					:title="__('PDF document')"
					width="100%"
					height="700px"
					class="block"
					type="application/pdf"
				></iframe>
			</div>
		</div>
		<div
			v-else-if="block.includes('{{ Audio')"
			class="not-prose my-5 overflow-hidden rounded-7"
		>
			<audio
				width="100%"
				class="block w-full"
				controls
				controlsList="nodownload"
			>
				<source :src="safeUrl(getId(block))" type="audio/mp3" />
			</audio>
		</div>
		<div
			v-else-if="block.includes('{{ Embed')"
			class="not-prose my-5 overflow-hidden rounded-7"
		>
			<iframe
				width="100%"
				height="400"
				class="block"
				:src="safeUrl(getId(block))"
				:title="__('Embedded content')"
				frameborder="0"
				allowfullscreen
			>
			</iframe>
		</div>
		<!-- //// Neoffice — the rendered Markdown gets `neo-lesson-md`: upstream's `.lesson-content` rules are applied nowhere, so a
		     capture showed at its natural width, up to the whole column, however small the part of the screen it shows. -->
		<!-- The directive sanitizes at the rich level, which is where the anchor-target
		     hook and the form-tag blocklist live. renderMarkdown only does the markdown pass. -->
		<div v-else class="neo-lesson-md" v-safe-html:rich="renderMarkdown(block)"></div>
	</div>
	<div v-if="quizId">
		<Quiz :quiz="quizId" />
	</div>
</template>
<script setup lang="ts">
import type { ComponentPublicInstance } from 'vue'
import Quiz from '@/components/QuizBlock.vue'
//// Neoffice — 36c69d63: the player for subscription-gated Infomaniak videos.
import SecureVideo from '@/components/SecureVideo.vue'
//// Neoffice — the link of a lesson to the learner's own Neoffice.
import InstanceLink from '@/components/InstanceLink.vue'
import { parseInstanceLink } from '@/utils/instanceLink'
//// Neoffice — the film of the software cut in steps and chapters.
import GuidedTour from '@/components/GuidedTour.vue'
import PdfBlock from '@/components/PdfBlock.vue'
//// Neoffice — upstream has its markdown-it here; it is shared with the editor, so that both read a lesson the same way.
import { renderMarkdown, splitLessonBody } from '@/utils/lessonMarkdown'
import { extractYoutubeID, getMacroArg } from '@/utils/lessonMacros'
import { usesWebkitPdfViewer } from '@/utils/pdfViewer'
import { safeUrl } from '@/utils/safeUrl'
import { guardVideoElementSkips } from '@/utils/videoSkipGuard'

//// Neoffice — a789500f: upstream declares no emit here. The Infomaniak iframe is the
//// only player whose end-of-video the parent cannot observe from the DOM, so it has to
//// be forwarded; Lesson.vue turns it into markProgress() + trackVideoWatchDuration().
const emit = defineEmits(['video-ended'])

const inlinePdf = usesWebkitPdfViewer()

//// Neoffice — 36c69d63 / a789500f: two props upstream does not have. `lessonName`
//// because the server refuses to sign a media the lesson does not cite, and `videos`
//// (LMS Video Watch Duration rows) so playback resumes where the learner stopped.
const props = withDefaults(
	defineProps<{
		content: string
		youtube?: string
		quizId?: string
		lessonName?: string
		// [{ source, watch_time }] from LMS Video Watch Duration, for this member.
		videos?: { source: string; watch_time: number | string }[]
	}>(),
	{ videos: () => [] }
)

//// Neoffice — a789500f: the resume position, read from the watch-duration rows.
// The registry stores secure videos under `infomaniak:<media>`.
const watchedSeconds = (media: string): number => {
	const row = props.videos?.find((v) => v.source === `infomaniak:${media}`)
	return row ? Number(row.watch_time) || 0 : 0
}

const getId = (block: string): string => {
	// Guard the match: a malformed `{{ PDF() }}` / unbalanced-quote macro yields
	// null, and the old unguarded [1] threw and killed the whole lesson render.
	return getMacroArg(block) ?? ''
}

const guardMacroVideo = (
	el: Element | ComponentPublicInstance | null
): void => {
	if (el instanceof HTMLVideoElement) guardVideoElementSkips(el)
}

// Both authoring paths (the `youtube` field and the `{{ YouTubeVideo }}` macro)
// must land in the same Plyr-wrapped `.video-player` the EditorJS embed block
// renders. A bare <iframe> is invisible to the watch tracker in Lesson.vue, so
// enforce_video_completion saw "no video" and auto-completed on the dwell timer.
// Falsy id => render nothing rather than a Plyr player with no video, which
// would suppress the dwell timer and leave the lesson uncompletable.
const youtubeEmbedId = (source: string | undefined): string =>
	source ? extractYoutubeID(source) : ''
</script>

<!-- //// Neoffice — these rules were in Lesson.vue: the editor shows the same pieces (utils/lessonSource.ts) and must give them the same look. -->
<style>
/* //// Neoffice — captures in a lesson follow the manual (wiki `neoffice-wiki.css`, section 3): never wider than the text, then a size
 * class set on the <img> by the author — `img-xs` 240px, `img-sm` 400px, `img-md` 640px, `img-lg` 900px, `img-full` the whole column —
 * so a capture of a small dialog is not shown as large as a full screen. The default is 720px, narrower than the manual's text width
 * because a lesson sits next to numbered steps. `img-center` centres. A class survives the sanitizer; Markdown `![]()` cannot carry one,
 * so a sized capture is written `<img class="img-md" src="…" alt="…">`. A size is a ceiling, never wider than the column: 900px in a
 * 770px column ran under the side panel. A whole-screen capture (1440px wide) is `img-full`, a piece of the menu `img-sm`. */
.neo-lesson-md img {
	max-width: min(100%, 720px);
	height: auto;
	border-radius: 8px;
	margin: 1.5rem auto 1.5rem 0;
	display: block;
}
.neo-lesson-md img.img-xs {
	/* //// Neoffice — see the block marker above: size is a ceiling (638252096) */
	max-width: min(100%, 240px);
}
.neo-lesson-md img.img-sm {
	/* //// Neoffice — see the block marker above: size is a ceiling (638252096) */
	max-width: min(100%, 400px);
}
.neo-lesson-md img.img-md {
	/* //// Neoffice — see the block marker above: size is a ceiling (638252096) */
	max-width: min(100%, 640px);
}
.neo-lesson-md img.img-lg {
	/* //// Neoffice — see the block marker above: size is a ceiling (638252096) */
	max-width: min(100%, 900px);
}
.neo-lesson-md img.img-full {
	/* //// Neoffice — `img-full` is the whole COLUMN in upstream terms, up to 1450px on a large screen: a whole-screen capture filled the page. Capped at 960px
	 * like the manual (wiki `neoffice-wiki.css`, `img-full`), 10 October 2026 (Daniel: "in places it shows too big"). */
	width: 100%;
	max-width: min(100%, 960px);
}
.neo-lesson-md .neo-side {
	/* //// Neoffice — a capture of a panel (a piece of the menu, a dialog) with the numbered list that explains it: the capture on the left, the numbers
	 * and their texts on the right, so that the list is read next to what it describes instead of under a picture with a blank half (Daniel, 10 October
	 * 2026: "show the numbers beside the view"). In a lesson: <div class="neo-side"> + a blank line + the <img> + a blank line + the list + a blank
	 * line + </div>. The blank lines let the Markdown inside the div be parsed. Under 640px the two stack. */
	display: flex;
	flex-wrap: wrap;
	align-items: flex-start;
	gap: 1rem 2rem;
	margin: 1.5rem 0;
}
.neo-lesson-md .neo-side > img:not(.img-full) {
	/* //// Neoffice — beside its list a capture is at most 480px tall (560px when it stands alone): "a bit big" (Daniel, 10 October 2026).
	 * //// The selector is as specific as the general height cap below it, which comes later in the file, so it has to repeat `:not(.img-full)`. */
	flex: 0 1 auto;
	margin: 0;
	max-height: 480px;
}
.neo-lesson-md .neo-side > ol,
.neo-lesson-md .neo-side > ul {
	flex: 1 1 300px;
	min-width: 0;
	margin: 0;
}
.neo-lesson-md img:not(.img-full) {
	/* //// Neoffice — a tall capture (a piece of the menu, a dialog) is capped in height as well as in width: 400px wide and 750px tall filled a screen
	 * of its own. Width and height stay `auto`, so the ratio is kept and the capture just gets narrower. */
	max-height: 560px;
}
.neo-lesson-md img.img-center {
	margin-left: auto;
	margin-right: auto;
}
</style>
