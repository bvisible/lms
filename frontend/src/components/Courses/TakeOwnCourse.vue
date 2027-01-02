<!-- //// Neoffice — added file (no upstream equivalent): the button of a course for someone who manages it, on the card of its editor.
//// Upstream puts a greyed sample of the learner's button there: it stays (the slot) where they cannot take the course. Why: ownCourse.ts. -->
<template>
	<div v-if="enrolled" class="space-y-2">
		<ProgressBar :progress="progress" :label="__('Course progress')" />
		<Button
			:variant="certificateIsNext ? 'subtle' : 'solid'"
			size="md"
			class="w-full"
			:route="lessonRoute"
		>
			<template #prefix>
				<span class="lucide-book-text size-4" />
			</template>
			{{ progress ? __('Continue Learning') : __('Start Learning') }}
		</Button>
		<Button
			v-if="certificateIsNext"
			variant="solid"
			size="md"
			class="w-full"
			:loading="certificate.loading"
			@click="certificate.submit({ course: course.data?.name })"
		>
			<template #prefix>
				<span class="lucide-graduation-cap size-4" />
			</template>
			{{ __('Get Certificate') }}
		</Button>
	</div>
	<Button
		v-else-if="isOpenToTeam(course.data)"
		variant="solid"
		size="md"
		class="w-full"
		:loading="enrolling"
		@click="enrol()"
	>
		<template #prefix>
			<span class="lucide-book-text size-4" />
		</template>
		{{ __('Enroll Now') }}
	</Button>
	<slot v-else />
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { Button, call, createResource, toast } from 'frappe-ui'
import { useRouter } from 'vue-router'
import ProgressBar from '@/components/ProgressBar.vue'
import type { CourseDetails, Resource } from '@/types'
import { openFirstLesson } from '@/utils/firstLesson'
import { openExternal } from '@/utils/openExternal'
import { isOpenToTeam, takesCourse } from '@/utils/ownCourse'
import { resourceErrorMessage } from '@/utils/resource'

const props = defineProps<{ course: Resource<CourseDetails | null> }>()
const router = useRouter()

const membership = computed(() => props.course.data?.membership)
const enrolled = computed<boolean>(() => takesCourse(membership.value))
const progress = computed<number>(() => membership.value?.progress ?? 0)

const lessonRoute = computed(() => {
	const [chapterNumber, lessonNumber] = (
		props.course.data?.current_lesson || '1-1'
	).split('-')
	return {
		name: 'Lesson',
		params: {
			courseName: props.course.data?.name,
			chapterNumber,
			lessonNumber,
		},
	}
})

const enrolling = ref(false)
// Leaving the page while the enrolment is on its way: the lesson must not open after.
let left = false
onBeforeUnmount(() => (left = true))

async function enrol(): Promise<void> {
	if (enrolling.value) return
	enrolling.value = true
	let opened = false
	try {
		await call('lms.lms.neoffice_own_course.take_course', {
			course: props.course.data?.name,
		})
		if (left) return
		opened = openFirstLesson(router, props.course.data)
		if (!opened) props.course.reload()
	} catch (error) {
		toast.error(resourceErrorMessage(error))
	} finally {
		if (!opened) enrolling.value = false
	}
}

// As on the learner's card (CourseCardOverlay.vue): an evaluated certificate is booked from the lesson instead.
const certificateIsNext = computed<boolean>(() => {
	const course = props.course.data
	return Boolean(
		course?.enable_certification &&
			!course.evaluation &&
			(!course.paid_certificate || membership.value?.purchased_certificate) &&
			progress.value >= 100
	)
})

const certificate = createResource({
	url: 'lms.lms.doctype.lms_certificate.lms_certificate.create_certificate',
	makeParams: (values: { course?: string }) => ({ course: values.course }),
	onSuccess(data: { name: string; template: string }) {
		openExternal(
			`/api/method/frappe.utils.print_format.download_pdf?doctype=LMS+Certificate&name=${
				data.name
			}&format=${encodeURIComponent(data.template)}&no_letterhead=1`
		)
	},
})
</script>
