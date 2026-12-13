<template>
	<PageHeader :breadcrumbs="breadcrumbs" />
	<PageBody>
		<template #name>
			<span class="flex items-center gap-x-2">
				{{ program.data?.name }}

				<!-- //// Neoffice — port of upstream b9aa0c49: members only (is_member), see the script -->
				<Badge
					v-if="program.data?.is_member"
					:theme="program.data.progress < 100 ? 'amber' : 'green'"
				>
					{{ program.data.progress }}% {{ __('completed') }}
				</Badge>

				<Tooltip
					v-if="program.data?.enforce_course_order"
					side="right"
					:text="
						__(
							'Courses must be completed in order. You can only start the next course after completing the previous one.'
						)
					"
				>
					<span class="lucide-info size-3 cursor-pointer" />
				</Tooltip>
			</span>
		</template>

		<!-- //// Neoffice — port of upstream b9aa0c49: members only (is_member), see the script -->
		<div v-if="program.data?.is_member" class="px-5 pb-10">
			<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 mb-5">
				<div
					v-for="course in program.data.courses"
					:key="course.name"
					class="relative group"
					:class="
						(course.eligible && program.data.enforce_course_order) ||
						!program.data.enforce_course_order
							? 'cursor-pointer'
							: 'cursor-default'
					"
				>
					<CourseCard
						:course="course"
						@click="openCourse(course, program.data.enforce_course_order)"
					/>
					<div
						v-if="!course.eligible && program.data.enforce_course_order"
						class="absolute inset-0 flex flex-col items-center justify-center space-y-2 text-ink-base rounded-5 invisible group-hover:visible [@media(hover:none)]:group-active:visible"
						:style="{
							background:
								'radial-gradient(circle, darkgray 0%, lightgray 100%)',
						}"
					>
						<span class="lucide-lock-keyhole size-5" />
						<span class="font-medium text-center leading-5 px-10">
							{{
								__('Please complete the previous course to unlock this one.')
							}}
						</span>
					</div>
				</div>
			</div>
		</div>
	</PageBody>
</template>
<script setup lang="ts">
//// Neoffice — port of upstream b9aa0c49: no generic API call, no injected user (see the resource below)
import { computed } from 'vue'
import PageHeader from '@/components/Layouts/PageHeader.vue'
import PageBody from '@/components/Layouts/PageBody.vue'
//// Neoffice — port of upstream b9aa0c49: `call` is no longer needed (see the resource below)
import { Badge, createResource, Tooltip, usePageMeta } from 'frappe-ui'
import { sessionStore } from '@/stores/session'

import { useRouter } from 'vue-router'
import CourseCard from '@/components/CourseCard.vue'

const { brand } = sessionStore()
const router = useRouter()
//// Neoffice — port of upstream b9aa0c49: no injected $user, the server says whether the viewer is a member

const props = defineProps<{
	programName: string
}>()

// //// Neoffice — port of upstream frappe/lms b9aa0c49 (develop): members only, and
// //// get_program_details says whether the viewer is one. The page used to ask the generic API
// //// for the viewer's member row, filtering on `member`, a field only the program's staff read;
// //// frappe v15.130 refuses that filter (frappe#46659) and a learner could not open the program.
const program = createResource({
	url: 'lms.lms.utils.get_program_details',
	params: {
		program_name: props.programName,
	},
	//// Neoffice — port of upstream b9aa0c49: the check and the data come from one call
	auto: true,
	onSuccess(data: { is_member?: boolean }) {
		if (!data.is_member) router.push({ name: 'Programs' })
	},
	onError() {
		router.push({ name: 'Programs' })
	},
})

const openCourse = (course: any, enforceCourseOrder: boolean) => {
	if (!course.eligible && enforceCourseOrder) return
	router.push({
		name: 'CourseDetail',
		params: { courseName: course.name },
	})
}

const breadcrumbs = computed(() => {
	return [
		{ label: __('Programs'), route: { name: 'Programs' } },
		{
			label: props.programName,
			route: {
				name: 'ProgramDetail',
				params: { programName: props.programName },
			},
		},
	]
})

usePageMeta(() => {
	return {
		title: props.programName,
		icon: brand.favicon,
	}
})
</script>
