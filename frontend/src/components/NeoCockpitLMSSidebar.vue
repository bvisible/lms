<!-- //// Neoffice — added file (no upstream equivalent), 2c0b294c, then 39bc2311
//// (menu declared explicitly, like Drive), c5cdc270 (no desk icons for a learner),
//// c1d10eb2 (menu in English on an anonymous visitor's first visit), b0bf03f1
//// (course categories in the sidebar) and the full row for a desk user (remote assistance).
//// The LMS-side adapter of the cockpit: it builds the nav from the LMS routes and hands
//// it to NeoCockpitBridge, and renders upstream's <AppSidebar> when the bundle fails,
//// so a cockpit outage degrades to the upstream sidebar instead of an empty page.
//// At the merge: kept whole. -->
<template>
	<AppSidebar v-if="failed" />
	<NeoCockpitBridge
		v-else
		:surface-app="surfaceApp"
		:utilities="utilities"
		:context-nav="contextNav"
		:navigate="navigate"
		:on-search="openSearch"
		@failed="failed = true"
	/>
	<CommandPalette v-if="!failed" v-model="settingsStore.isCommandPaletteOpen" />
</template>

<script setup>
/**
 * LMS flavor of the shared Neoffice chrome (NeoCockpit).
 *
 * The nav below is declared EXPLICITLY, the way Drive does it — it is not
 * mapped from getSidebarLinks(). Two reasons:
 *
 *  1. A paying learner must see a learner's menu. Upstream's list carries items
 *     that belong to a platform back-office (job board, plaftorm statistics)
 *     and shows them to everyone; on a course a customer paid for, that reads
 *     as having wandered into someone else's admin.
 *  2. Mapping upstream means every upstream merge can silently change our menu.
 *     Declaring it decouples the two — the 513-commit merge of 2026-07-29 got
 *     away with it by luck.
 *
 * Adding an entry is therefore a decision, not an inheritance.
 *
 * The native AppSidebar stays as an automatic fallback (bundle missing,
 * kill-switch, boot failure). Recipe: neoffice ADR-015.
 */
import AppSidebar from '@/components/Sidebar/AppSidebar.vue'
import NeoCockpitBridge from '@/components/NeoCockpitBridge.vue'
import CommandPalette from '@/components/CommandPalette/CommandPalette.vue'

import { translationsReady } from '@/translation'
import { createResource } from 'frappe-ui'
import { usersStore } from '@/stores/user'
import { useSettings } from '@/stores/settings'
import { useRouter, useRoute } from 'vue-router'
import { ref, computed } from 'vue'

const router = useRouter()
const route = useRoute()
const settingsStore = useSettings()
const { userResource } = usersStore()

// Only categories that hold a published course — an entry filtering down to
// nothing is a dead end (a fresh LMS ships seven empty demo categories).
const categories = createResource({
	url: 'lms.lms.neoffice_catalogue.get_course_categories',
	cache: 'lms-course-categories',
	auto: true,
})
const failed = ref(false)

const surfaceApp = {
	name: 'lms',
	title: 'Learning',
	logo: '/assets/lms/frontend/learning.svg',
}

function navigate(r) {
	if (!r) return
	if (r.startsWith('/app') || r.startsWith('http')) window.location.href = r
	else router.push(r)
}

// Whoever runs the platform, as opposed to whoever learns on it.
const isStaff = computed(() => {
	const u = userResource?.data
	return Boolean(u?.is_moderator || u?.is_instructor || u?.is_evaluator)
})

// A portal learner has no webmail, no NORA and no desk — and the Notes icon
// navigates to /app/notes, which only answers with a permission error. Staff
// running the platform keep the full row, and so does a desk user taking a
// course: webmail, NORA and the help lifebuoy, whose « Demander de l'aide » is
// how they reach the support team from here (remote assistance, 03.10).
const deskUser = computed(() => userResource?.data?.user_type === 'System User')
const utilities = computed(() => (isStaff.value || deskUser.value ? null : []))

const item = (label, icon, routeName, activeFor = []) => ({
	label,
	icon: `lucide-${icon}`,
	active: [routeName, ...activeFor].includes(route.name),
	onClick: () => router.push({ name: routeName }),
})

const contextNav = computed(() => {
	// Reading route.name here keeps active states in sync with navigation, and
	// translationsReady so the labels are recomputed when the dictionary lands —
	// __() reads a non-reactive global, so a cold first visit would otherwise
	// keep the English strings captured before the fetch resolved.
	translationsReady.value
	const sections = [
		{
			items: [item(__('Home'), 'home', 'Home')],
		},
		{
			label: __('Learning'),
			items: [
				item(__('My courses'), 'book-open', 'Courses', [
					'CourseDetail',
					'Lesson',
					'SCORMChapter',
				]),
			],
		},
	]

	// The profile route is /user/:username, so this only works once the user
	// resource has resolved.
	const username = userResource?.data?.username
	if (username) {
		sections[1].items.push({
			label: __('My certificates'),
			icon: 'lucide-graduation-cap',
			active: route.name === 'ProfileCertificates',
			onClick: () =>
				router.push({ name: 'ProfileCertificates', params: { username } }),
		})
	}

	const cats = categories.data || []
	if (cats.length) {
		sections.push({
			label: __('Categories'),
			items: cats.map((c) => ({
				label: c.label,
				icon: 'lucide-tag',
				active: route.name === 'Courses' && route.query.category === c.name,
				badge: String(c.total),
				onClick: () =>
					router.push({ name: 'Courses', query: { category: c.name } }),
			})),
		})
	}

	if (isStaff.value) {
		sections.push({
			label: __('Manage'),
			items: [
				item(__('Batches'), 'users', 'Batches', ['BatchDetail']),
				item(__('Quizzes'), 'circle-help', 'Quizzes', [
					'QuizForm',
					'QuizSubmissionList',
				]),
				item(__('Statistics'), 'trending-up', 'Statistics'),
			],
		})
	}

	return sections
})

//// Neoffice — the shell's search field is the desk's answering bar (20.12.2026, « one bar »): the cockpit bundle opens it
//// (`openSearchBar`, which asks nora for it), and LMS's own palette answers when it does not open (a learner has no bar, a
//// failed load) or when the bundle is older. The field no longer says ⌘K: ⌘K is still LMS's palette, ⌘G is the field's key.
function openSearch() {
	const palette = () => { settingsStore.isCommandPaletteOpen = true }
	const openBar = window.NeoCockpit?.openSearchBar
	if (!openBar) return palette()
	openBar().then((opened) => { if (!opened) palette() }, palette)
}
</script>
