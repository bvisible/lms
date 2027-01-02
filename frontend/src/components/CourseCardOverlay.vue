<template>
	<div
		class="w-full max-w-sm overflow-hidden rounded-6 border border-outline-gray-2 bg-surface-base"
	>
		<!-- Inset like the editor's card, so media and content share one edge. -->
		<VideoPreview
			class="mx-5 mt-5 !w-auto !rounded-5"
			:video-link="course.data?.video_link"
			:fallback-image="course.data?.image"
		/>
		<div class="p-5">
			<div class="text-3xl-semibold text-ink-gray-9 mb-4">
				{{ priceLabel }}
			</div>
			<div v-if="!readOnlyMode">
				<!-- //// Neoffice — the course is done: its certificate is what is left to do, so it takes the solid button and stands
				//// with this one. Upstream keeps « Continue » solid and puts the certificate in grey against the facts below. -->
				<div
					v-if="membership"
					class="space-y-2"
					:class="certificateIsNext ? 'mb-2' : 'mb-8'"
				>
					<ProgressBar :progress="progress" :label="__('Course progress')" />
					<div v-if="lessonCounts.total" class="text-p-sm text-ink-gray-7">
						{{ lessonsCompletedLabel }}
					</div>
					<!-- //// Neoffice — see the note above -->
					<Button
						:variant="certificateIsNext ? 'subtle' : 'solid'"
						size="md"
						class="w-full"
						:route="{
							name: 'Lesson',
							params: {
								courseName: course.data?.name,
								chapterNumber: course?.data?.current_lesson
									? course?.data?.current_lesson.split('-')[0]
									: 1,
								lessonNumber: course?.data?.current_lesson
									? course?.data?.current_lesson.split('-')[1]
									: 1,
							},
							query: studentViewQuery(preview ?? null),
						}"
					>
						<template #prefix>
							<span class="lucide-book-text size-4" />
						</template>
						<span>
							{{ progress ? __('Continue Learning') : __('Start Learning') }}
						</span>
					</Button>
					<CertificationLinks
						v-if="!preview"
						:courseName="course.data.name"
						class="w-full"
					/>
				</div>
				<!-- //// Neoffice — d6d8abd2 « le bouton d'achat d'un cours part vers le panier ».
				//// Upstream sends a paid course to its own Billing route. When an Item sells the
				//// course we send the visitor to the shop product page instead, so the cart,
				//// TWINT, Stripe, the invoice and the accounting entries all come with it.
				//// At the merge: keep BOTH branches, and keep ours FIRST — upstream's Button
				//// below is the fallback, and the two are made exclusive by their order. -->
				<!-- //// Neoffice — both live at once would mean two checkouts for one course. -->
				<a
					v-else-if="course.data?.paid_course && actsAsLearner && shopRoute.data"
					:href="safeUrl(shopRoute.data)"
				>
					<Button variant="solid" size="md" class="w-full mb-8">
						<template #prefix>
							<span class="lucide-shopping-cart size-4" />
						</template>
						<span>
							{{ __('Buy this course') }}
						</span>
					</Button>
				</a>
				<Button
					v-else-if="course.data?.paid_course && actsAsLearner"
					variant="solid"
					size="md"
					class="w-full mb-8 text-p-base-medium"
					:route="{
						name: 'Billing',
						params: { type: 'course', name: course.data.name },
						query: studentViewQuery(preview ?? null),
					}"
				>
					<template #prefix>
						<span class="lucide-credit-card size-4" />
					</template>
					<span>
						{{ __('Buy this course') }}
					</span>
				</Button>
				<Alert
					v-else-if="course.data?.disable_self_learning && actsAsLearner"
					class="mb-4"
					:icon="false"
					:description="
						__('Contact the Administrator to enroll for this course')
					"
				/>
				<Button
					v-else-if="actsAsLearner"
					:loading="enrolling"
					@click="preview ? enrollInPreview() : enrollStudent()"
					variant="solid"
					class="w-full mb-8"
					size="md"
				>
					<template #prefix>
						<span class="lucide-book-text size-4" />
					</template>
					<span>
						{{ __('Enroll Now') }}
					</span>
				</Button>
				<!-- //// Neoffice — solid, and apart from the facts below: see the note above the learner's progress -->
				<Button
					v-if="certificateIsNext"
					variant="solid"
					class="w-full mb-8"
					:loading="certificate.loading"
					@click="fetchCertificate()"
					size="md"
				>
					<template #prefix>
						<span class="lucide-graduation-cap size-4" />
					</template>
					{{ __('Get Certificate') }}
				</Button>
			</div>
			<CourseIncludes
				:enrollments="course.data?.enrollments"
				:lessons="course.data?.lessons"
				:quizzes="course.data?.quiz_count"
				:hasVideo="Boolean(course.data?.video_link)"
				:certificate="certificateKind"
				:passAt="
					course.data?.built_with_ai && course.data?.require_passing_score
						? course.data?.passing_score
						: null
				"
				:evaluated="Boolean(course.data?.evaluation)"
			/>
		</div>
	</div>
</template>
<script setup lang="ts">
import { computed, inject, onBeforeUnmount, ref, watch } from 'vue'
import { openFirstLesson } from '@/utils/firstLesson'
import { Alert, Button, call, createResource, toast } from 'frappe-ui'
import type { FrappeResourceError } from 'frappe-ui'
import { resourceErrorMessage } from '@/utils/resource'
import { useRouter } from 'vue-router'
import CertificationLinks from '@/components/CertificationLinks.vue'
import ProgressBar from '@/components/ProgressBar.vue'
import VideoPreview from '@/components/VideoPreview.vue'
import CourseIncludes from '@/components/Courses/CourseIncludes.vue'
//// Neoffice — for the shop link below: upstream's urlAttributeSafety test covers every bound :href.
import { safeUrl } from '@/utils/safeUrl'
import { redirectToLogin } from '@/utils/login'
import { openExternal } from '@/utils/openExternal'
import { studentViewQuery } from '@/composables/useStudentView'
import type { CourseDetails, Resource, SessionUser } from '@/types'
import { isInstructorOf } from '@/utils/instructors'
import { certificateOffer } from '@/utils/courseForm'

const router = useRouter()
const user = inject<SessionUser>('$user')!
const readOnlyMode = (window as Window & { read_only_mode?: boolean })
	.read_only_mode

const props = defineProps<{
	course: Resource<CourseDetails | null>
	/** Student view: shows the card as a learner in that state would. */
	preview?: 'not-enrolled' | 'enrolled' | null
}>()

// `done` is called when the enrollment ended without opening a lesson, so the button stops loading.
const emit = defineEmits<{ enroll: [done: () => void] }>()

// The server answers a preview as a learner in that mode; an enrolled preview
// shows as enrolled while its own enrollment is still being created.
const membership = computed(() => {
	if (props.preview === 'enrolled') {
		return props.course.data?.membership ?? { progress: 0 }
	}
	// Shown as not enrolled whatever the course holds: Student view keeps this look while Enroll
	// Now opens the first lesson, when the course may already have come back as enrolled.
	if (props.preview === 'not-enrolled') return null
	return props.course.data?.membership ?? null
})

//// Neoffice — d6d8abd2: upstream has no shop route at all.
// Resolved once per course; null when no Item sells it, in which case the LMS
// checkout stays in place.
const shopRoute = createResource({
	url: 'lms.lms.neoffice_commerce.get_shop_route',
	makeParams: () => ({ course: props.course.data?.name }),
})
const enrolling = ref(false)
// Leaving the page while the enrollment is still on its way: the lesson must not open after.
let left = false
onBeforeUnmount(() => (left = true))

// Student view enrolls its author itself; the button loads meanwhile, as it does for a learner.
function enrollInPreview() {
	if (enrolling.value) return
	enrolling.value = true
	emit('enroll', () => (enrolling.value = false))
}

function enrollStudent() {
	if (enrolling.value) return
	if (!user.data) {
		toast.warning(__('You need to login first to enroll for this course'))
		setTimeout(() => {
			redirectToLogin()
		}, 500)
		return
	}
	const courseName = props.course.data?.name
	if (!courseName) return
	enrolling.value = true
	call('frappe.client.insert', {
		doc: {
			doctype: 'LMS Enrollment',
			course: courseName,
			member: user.data.name,
		},
	})
		.then(() => {
			if (left) return
			// Nothing to open: the card shows the course as enrolled instead.
			if (!openFirstLesson(router, props.course.data)) {
				enrolling.value = false
				props.course.reload()
			}
		})
		.catch((err: FrappeResourceError) => {
			// Reset only on failure: success opens the first lesson.
			enrolling.value = false
			const msg = resourceErrorMessage(err, 'Error')
			toast.warning(__(msg))
			console.error(err)
		})
}

const is_instructor = (): boolean =>
	isInstructorOf(props.course.data?.instructors, user.data?.username)

//// Neoffice — d6d8abd2: fetch the shop route as soon as the course name lands.
//// `immediate` covers the mount where it is already there.
watch(
	() => props.course.data?.name,
	(name) => {
		if (name) shopRoute.fetch()
	},
	{ immediate: true }
)

const priceLabel = computed<string>(() => {
	if (props.course.data?.paid_course) return props.course.data?.price || ''
	//// Neoffice — 7aeaa695 « un cours gratuit affichait « Libre » au lieu de « Gratuit » ».
	//// Upstream's source string is __('Free'); the note below says why we cannot use it.
	// Neoffice: NOT __('Free') — Frappe merges every app's translations into one
	// flat namespace, and `suite` legitimately renders "Free" as "Libre" for the
	// calendar's Free/Busy status. Loaded after lms, it won, so a gratis course
	// was labelled "Libre". A price-specific source string sidesteps the clash.
	return __('Free of charge')
})

const certificateKind = computed(() => certificateOffer(props.course.data))

const progress = computed<number>(() => membership.value?.progress ?? 0)

// The stored progress lags lesson edits, so count the outline's completed flags.
const outline = createResource({
	url: 'lms.lms.utils.get_course_outline',
	cache: [
		'course_outline_student',
		props.course.data?.name,
		'progress',
		props.preview ?? null,
	],
	makeParams() {
		return {
			course: props.course.data?.name,
			progress: true,
			student_view: props.preview ?? null,
		}
	},
}) as Resource<{ lessons?: { is_complete?: boolean }[] }[] | null>

watch(
	() => props.course.data?.membership && props.course.data.name,
	(name) => {
		if (name) outline.reload()
	},
	{ immediate: true }
)

const lessonCounts = computed(() => {
	const lessons = (outline.data || []).flatMap((c) => c.lessons || [])
	return {
		total: lessons.length,
		completed: lessons.filter((l) => l.is_complete).length,
	}
})

const lessonsCompletedLabel = computed<string>(() => {
	const { completed, total } = lessonCounts.value
	return total === 1
		? __('{0} of 1 lesson completed').format(completed)
		: __('{0} of {1} lessons completed').format(completed, total)
})

// An evaluated certificate is booked from CertificationLinks instead.
const canGetCertificate = computed<boolean>(() => {
	const course = props.course.data
	const membership = course?.membership
	return Boolean(
		course?.enable_certification &&
			!course.evaluation &&
			(!course.paid_certificate || membership?.purchased_certificate) &&
			(membership?.progress ?? 0) >= 100
	)
})

//// Neoffice — see the note above the learner's progress
const certificateIsNext = computed<boolean>(
	() => canGetCertificate.value && !props.preview
)

const certificate = createResource({
	url: 'lms.lms.doctype.lms_certificate.lms_certificate.create_certificate',
	makeParams(values: { course?: string }) {
		return {
			course: values.course,
		}
	},
	onSuccess(data: { name: string; template: string }) {
		openExternal(
			`/api/method/frappe.utils.print_format.download_pdf?doctype=LMS+Certificate&name=${
				data.name
			}&format=${encodeURIComponent(data.template)}&no_letterhead=1`
		)
	},
}) as Resource<{ name: string; template: string } | null>

const fetchCertificate = () => {
	if (certificate.loading) return
	certificate.submit({
		course: props.course.data?.name,
		member: user.data?.name,
	})
}

const isAdmin = computed<boolean>(() => {
	return Boolean(user.data?.is_moderator) || is_instructor()
})

const actsAsLearner = computed<boolean>(
	() => Boolean(props.preview) || !isAdmin.value
)
</script>
