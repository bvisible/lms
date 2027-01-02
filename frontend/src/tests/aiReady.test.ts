//// Neoffice — added file (no upstream equivalent)
// Whether a model answers on this site (composables/useAiReady.ts): asked once for the page, and never of a server that refused.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope, nextTick, reactive, ref } from 'vue'

const state = vi.hoisted(() => ({ resource: null as any, fetch: null as any }))

vi.mock('frappe-ui', () => ({ createResource: () => state.resource }))

const load = async () => {
	vi.resetModules()
	return (await import('@/composables/useAiReady')).useAiReady
}

// What frappe-ui's createResource does with these fields (resources/resources.js): a refusal leaves `fetched` at false.
const answers = (data: { ready: boolean } | null) => {
	state.fetch = vi.fn(async () => {
		state.resource.loading = true
		await Promise.resolve()
		if (data) Object.assign(state.resource, { data, fetched: true })
		state.resource.loading = false
	})
	state.resource = reactive({ data: null, fetched: false, loading: false, fetch: () => state.fetch() })
}

const settle = async () => {
	for (let i = 0; i < 10; i++) await nextTick()
}

describe('useAiReady', () => {
	const scope = () => effectScope()
	beforeEach(() => answers({ ready: true }))

	it('asks once, whatever the number of screens, and says a model answers', async () => {
		const useAiReady = await load()
		const [one, two] = scope().run(() => [useAiReady(), useAiReady()])!
		expect(one.value).toBe(false)
		await settle()
		expect([one.value, two.value]).toEqual([true, true])
		expect(state.fetch).toHaveBeenCalledTimes(1)
	})

	it('does not ask again when the server refuses', async () => {
		answers(null)
		const useAiReady = await load()
		const ready = scope().run(() => useAiReady())!
		await settle()
		expect(ready.value).toBe(false)
		expect(state.fetch).toHaveBeenCalledTimes(1)
	})

	it('asks nothing for a person who builds no course, and asks once they do', async () => {
		const useAiReady = await load()
		const builds = ref(false)
		const ready = scope().run(() => useAiReady(() => builds.value))!
		await settle()
		expect(state.fetch).not.toHaveBeenCalled()
		builds.value = true
		await settle()
		expect(ready.value).toBe(true)
		expect(state.fetch).toHaveBeenCalledTimes(1)
	})
})
