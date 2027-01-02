# Neoffice fork markers — `bvisible/lms`

Every change we made to code we did not write carries a `//// Neoffice` comment saying
**why** (see `CLAUDE.md`, rule "mark every change to code that is not ours"). At the next
upstream merge, `grep -rn "////"` gives the complete map of OUR intent versus theirs.

This file is the other half of that map: the divergences that **cannot carry a comment**
(JSON, binaries, build artifacts) and the hunks a comment cannot reach (an attribute list
inside an opening tag). The checker (`bvisible/neoffice-ci` → `scripts/fork_markers.py`)
reads this file and treats a not-commentable path named here as marked.

```bash
python3 fork_markers.py check --base e844cab243f2caa3f57227a62c4fe615339c067c --head HEAD
```

## lms

### The true base (do not trust the branch name)

> **2026-12-30 — the base moved to the upstream tag `v16.9.0`** (`e844cab243f2caa3f57227a62c4fe615339c067c`), merged on
> top of `v16.8.0` (`85fd526ca`): 53 commits, see the merge record below. Our branch is `version-16`, for Frappe 16;
> `version-15` receives nothing any more. The checker is run with `--base e844cab2`. Measure the next merge with
> `git merge-tree --write-tree origin/version-16 <upstream tag v16.x>`. The notes that follow are history.

> **2026-12-11 — the base moved to the upstream tag `v15.0.1`** (`a96387e0a80a29c666a1228d2d2bfa79ad57d5a9`, "chore(release):
> Bumped to Version 15.0.1"), merged on top of `v15.0.0`: 3 upstream commits (the payments release number read by framework
> version, and the version bump), no conflict. The checker is run with `--base a96387e0`. Measure the next merge with
> `git merge-tree --write-tree origin/version-15 upstream/version-15`. The `version-15-hotfix` branch (161 commits, none released
> yet) is NOT merged: three of its security fixes are ported by hand, under contract (next section); the rest arrives with
> the release that carries it.

> **2026-11-13 — the fork follows upstream's `version-15` line.** `frappe/lms` now maintains a
> `version-15` branch (tags `v15.x`, first `v15.0.0`), the line for frappe v15:
> `[tool.bench.frappe-dependencies]` is `>=15.121.0,<16.0.0`. `develop` requires frappe 17, and `main`
> (v2.x) promises nothing about v15 any more. **The base is the upstream tag `v15.0.0`**
> (`8db37c3fb9baa094315a5fa343b6aff5e7b7b56b`, 2026-11-04, which contains `v2.69.0`); the checker is run
> with `--base 8db37c3f`. Merge from `upstream/version-15` (`git fetch upstream version-15`), never from
> `main` or `develop` again. The `version-15` line backports `main`'s fixes as other commits, so the first
> merge from it cost 20 conflicts instead of 12; later ones follow that line only.
> What the 2026-11-13 merge changed in our code: upstream's `version-15` line made its own fixes for
> frappe v15, and they replace ours — `add_students_to_batch` refuses a missing member (`require_user`),
> `LearningSearch.build_index` no longer wraps errors, the File hook defers to core's check
> (`core_file_has_permission`, where ours returned `None`), `get_frappe_version` comes from `frappe.utils`
> again (frappe >=15.95), the tests use `FrappeTestCase`, `enforce_role_gates` (the `before_tests` hook)
> makes `only_for` refuse under the test runner as our `guards_enforced()` does, and seven tests we skipped
> on v15 run again (two skips remain: a PNG fixture, `set_value(None)` on a datetime). `markdown` and `lxml`
> left the dependencies (upstream uses frappe's `markdown2`); our `beautifulsoup4<5` stays for suite.
> The SPA moved to TypeScript: `Quiz.vue`, `QuizBlock.vue`, `LessonContent.vue` and `Lesson.vue` carry our
> quiz window, "Check Answer", protected video and instance link on upstream's typed components; "nothing
> answered, nothing sent" on leaving the page no longer applies to a proctored quiz. `build-frontend.yml`
> builds beside frappe `v16.55.2`'s `ui` (`3d1284c5`), the `version-16` commit upstream's `v15.0.0` was
> released against (upstream's own tests check out frappe `version-16`). `upstream-preview.yml` runs our
> code on upstream frappe: it names no lms branch.

> **2026-10-24 — the base moved to the upstream tag `v2.67.1`** (`c51661b164acd7df87e54a6d8d47a4e67985ff68`,
> branch `main`, the line that still accepts frappe v15: `[tool.bench.frappe-dependencies]` is
> `>=15.121.0,<17.0.0`; `develop` now requires frappe 17). The checker is run with
> `--base c51661b1`. The table and the proof below describe the previous merge (`8e3b5d8e`, 2026-07-29)
> and are kept as history. What the 2026-10-24 merge changed in our code:
> `CourseDetail.vue` — the learner view button on every tab now opens upstream's `Lesson` route in
> `studentView` mode (upstream dropped the editor's preview mode); `LessonContent.vue` — YouTube goes
> through upstream's Plyr player (it already uses `youtube-nocookie`, and the watch tracker only sees Plyr),
> so `youtubeEmbed.ts` is gone; `Quiz.vue` — our quiz window texts and `Check Answer` re-applied on
> upstream's new layout, the `quiz.reload()` workaround dropped (upstream's quiz resource is
> instance-local); `utils.py` — upstream's `can_view_course` replaces our `course_is_visible` on the
> outline (the catalogue and lesson paths keep ours); `hooks.py` — `LMS Course` and `LMS Settings` appear
> on both sides of `doc_events` and are merged into one entry each; `build-frontend.yml` — builds
> beside a pinned `frappe/ui` checkout, which the SPA now links as `@framework/ui`.

| Fact | Value |
|---|---|
| Our branch | `origin/version-15` |
| Upstream | `frappe/lms`, default branch `develop` (since 2026-11-13 this fork follows its `version-15` branch, see above) |
| **BASE** | **`8e3b5d8eb4d3f26dbf14c0bf4d6522702d20ffbc`** — 2026-07-29, "Merge pull request #2621 from Bowrna/fix_link_open_in_newtab" |
| How it was found | `git merge-base origin/version-15 upstream/develop` **and** `… upstream/main` both answer this same commit; it is an ancestor of both (`git merge-base --is-ancestor` → yes for `develop` and for `main`) |
| Is upstream's tip contained in ours? | **No.** `git merge-base --is-ancestor upstream/develop origin/version-15` → no. (The webshop fork did contain it; this one does not — the branch name is not the base.) |
| `git describe --tags 8e3b5d8e` | `assets-develop-100-g8e3b5d8e`; tags containing it: `v2.61.0`, `v2.62.0`, `v2.62.1` |
| Merged into our branch by | `09ddea15` — "Merge upstream/develop into version-15 (513 commits, 2026-06-05 → 2026-07-29)" |

### Attribution proof

*Measured on `541022e3`, the tip of `version-15` just before this marking pass. The absolute
counts grow with every commit — re-measure them; what must stay true is the **ratio**: every
commit since BASE is ours.*

* `git rev-list 8e3b5d8e..origin/version-15` → **111 commits**.
* `git rev-list origin/version-15 ^8e3b5d8e ^upstream/develop` → **111 commits**, the same set:
  since BASE our branch contains **no upstream commit at all**. Everything after the base is ours.
* Authors of those 111: 93 Jérémy Christillin, 17 `github-actions[bot]` (the commit-the-build
  asset bot), 1 `neoffice-fork-bot` (the marker bot).
* `git log --format=%B 8e3b5d8e..origin/version-15 | grep -c "cherry picked from commit"` → **0**.
  There is **no upstream backport** on this branch; nothing to drop at the merge for that reason.
* Sampled with `git blame` (no `-w`) on unmarked hunks — every sampled line resolves to one of
  those 111 commits (`36c69d63`, `d6d8abd2`, `d3b10e3f`, `d8908dad`, `74ad6ff0`, `7aeaa695`…).
* Files changed BASE..HEAD: **482** (this manifest included), of which **37 are source**; the
  other 445 are skipped by the checker — 438 built SPA files, 5 CI workflows, 1 PO file, and
  this file.
* State of the map after the pass: `check --base 8e3b5d8e --head <tip>` went from **57 unmarked
  hunks to 5** — and those 5 are the build artifacts and the one unreachable hunk listed above,
  each documented here. Marker lines went from **23 in 6 files to 241 in 31 files** (counted
  outside `lms/public/frontend/`, `.github/` and this manifest).

### Fork contracts (`scripts/fork_contracts.py` of `bvisible/neoffice-ci`)

The security fixes of 2026-12-11 and 2026-12-13 were ports; upstream `v16.9.0` carries every one of them, word for word, and
the rows stay to notice the day one of them leaves. The others are decisions of ours. If a row turns red, upstream put the old
code back (or moved it): read the merge, keep the fix.

| Contract | Rule | Pattern | Why |
| --- | --- | --- | --- |
| `lms/lms/utils.py` | present | `^\s*doc\.reply = sanitize_rich_text\((restore_private_media_links\()?doc\.reply\b` | 2026-12-11: a discussion reply is cleaned before it is stored and mailed (it was kept as typed, and the e-mail renders it as HTML). 2026-12-29: on version-16 upstream carries the fix and first gives the private files of the reply their own address back, inside the same call: both forms are accepted, a reply that skips the cleaning is not |
| `lms/lms/doctype/course_lesson/course_lesson.py` | present | `def _authoring_courses\(doc\)` | 2026-12-11: only the authors of a lesson's course create, write or delete it; any Course Creator wrote any lesson |
| `lms/lms/api.py` | present | `@frappe\.whitelist\(methods=\["POST"\]\)` | 2026-12-11: the methods that change state accept POST only (a GET is not checked for a CSRF token and only the database is rolled back) |
| `lms/lms/neoffice_commerce.py` | present | `@frappe\.whitelist\(allow_guest=True, methods=\["POST"\]\)` | 2026-12-11: `add_offer_to_cart` puts a line in a visitor's cart: POST only (the shop page posts it) |
| `lms/lms/neoffice_video.py` | present | `@frappe\.whitelist\(methods=\["POST"\]\)` | 2026-12-11: `start_upload` starts a background upload and deletes the local file: POST only (the desk script posts it) |
| `lms/tests/security/test_mutating_endpoints_post_only.py` | present | `def test_get_is_refused_for_every_mutating_endpoint` | 2026-12-11: upstream's test of the rule above, with our readers and our link-opened endpoints (`enter`, `open_instance`) in its lists; a new whitelisted method of ours is POST-only or listed there |
| `lms/lms/utils.py` | present | `program\.is_member = bool\(is_member\)` | 2026-12-13: `get_program_details` tells the viewer whether they are a member (port of upstream `b9aa0c49`, on `develop` only); the page can no longer filter the member rows by `member`, a field of permission level 1 that frappe v15.130 refuses to filter for a learner |
| `frontend/src/App.vue` | present | `v-if="canHaveDraft && aiReady"` | 2026-12-30: upstream 16.9 offers its AI (« Lumi ») on every site and asks for the key of an outside provider. Our servers call our own models only: nothing of it shows until one is set up in Flow (`frontend/src/composables/useAiReady.ts`). Here, the panel « Make this course yours » |
| `frontend/src/pages/Home/*.vue` | absent | `<AiConnect` | 2026-12-30: as above, the card « Connect an AI provider » of the two home pages of a trainer |
| `frontend/src/pages/Courses/NewCoursePage.vue` | present | `if \(!aiReady\.value\) return 'write'` | 2026-12-30: as above, a new course opens on the page its author writes, without the card « Draft it with AI » |
| `frontend/src/pages/Courses/NewCoursePage.vue` | present | `<NeoNoraCourse @open="writeWithNora"` | 2027-01-01: « Write with Nora » is offered above the page of a new course (neoffice-maintenance#4362). It stood in `NewCourseForm.vue`, which upstream 16.9 removed without a word; test: `newCoursePageNora.test.ts` |
| `frontend/src/pages/Lesson.vue` | present | `takesCourse\(lesson\.data\?\.membership\)` | 2027-01-02: whoever manages a course and enrolled in it reads its lessons as any learner; upstream 16.9 sends them to the editor, and nobody of a team that manages the courses could take one (`utils/ownCourse.ts`) |
| `frontend/src/components/Courses/CourseEditCard.vue` | present | `<TakeOwnCourse :course="course">` | 2027-01-02: as above, the button that enrols them (`neoffice_own_course.py`); upstream shows a greyed sample of it |
| `frontend/src/utils/lessonKind.ts` | absent | `^(?!\s*//).*__\('Reading'\)` | 2027-01-02: this bare word is the reading of a meter for another app of the site: a lesson said « Relevé ». Ours says « To read » |
| `lms/lms/permissions.py` | present | `if has_active_course_access\(lesson_row\.course, user\):` | 2026-12-30: a lapsed subscription closes the lesson; upstream opens it on enrolment alone |
| `lms/lms/doctype/lms_coupon/lms_coupon.py` | present | `^\tdef _set_defaults\(self\):` | 2027-01-02: a coupon whose currency is left blank follows the regular price, as its field says. Frappe filled it with the currency of the site (ERPNext always sets one): on a site in CHF, the coupon of a course in EUR was refused. Goes when upstream keeps it blank itself |
| `lms/www/_lms.py` | present | `get_version\(\) if get_version else texts_version\(` | 2027-01-02: the browser keeps the texts of the pages, under a version that changes with them. Without it a page loads the dictionary of the whole site again, 12 MB on an ERP |
| `lms/lms/doctype/lms_certificate/lms_certificate.py` | present | `attachments=\[self\._as_attachment\(\)\]` | 2027-01-02: the mail of a certificate brings the certificate; upstream's link refuses a reader who is not signed in |
| `frontend/src/*.vue` | absent | `^(?!\s*//).*__\('(Free\|Correct)'\)` | 2027-01-02: these two bare words belong to other apps of the site, which read them as « Libre » (a free slot) and « Corriger » (the verb): a free course and a right answer said so. Ours are `Free of charge`, `With a price` (not `Paid`, a settled bill) and `Correct answer`. Goes when `__` keeps the words of an app apart |
| `frontend/src/*.ts` | absent | `^(?!\s*//).*__\('(Free\|Correct)'\)` | 2027-01-02: as above |
| `lms/lms/api.py` | present | `frappe\.delete_doc\("Course Lesson", lesson, ignore_permissions=True\)` | 2027-01-02: the author of a course who is no Moderator deletes a lesson of it, as they delete a chapter; upstream's outline offers it and its server refuses. Goes with upstream's role « LMS Instructor » |
| `lms/lms/utils.py` | absent | `^\t+details\.(original\|total\|discount)_amount_formatted = fmt_money` | 2027-01-02: the summary of the payment page says the currency and the cents; upstream rounds to the unit, and `fmt_money` drops the currency on our sites: a course of CHF 89.90 was « 90 » where it is paid |
| `lms/lms/utils.py` | present | `if not \(can_access_course\(docname\) if doctype == "LMS Course" else can_view_batch\(docname\)\):` | 2027-01-02: `get_order_summary` refuses the price of a draft to whoever is neither its author nor its learner; upstream tells it to any signed-in account |
| `lms/lms/doctype/course_lesson/course_lesson.py` | present | `if has_guided_tour\(details\.body\):` | 2027-01-02: a guided tour (`{{ GuidedTour("…") }}`) is the film of its lesson: without it a passed quiz finishes the lesson before the tour was watched. Only where an app declares `neoffice_lms_tour_player` |
| `frontend/src/pages/Lesson.vue` | present | `guidedToursWatched\.value &&` | 2027-01-02: a lesson waits for its guided tours as for its films (`utils/guidedTour.ts`, `GuidedTour.vue`); they say it from a frame, upstream only knows `<video>` and Plyr |
| `frontend/src/pages/Programs/ProgramDetail.vue` | absent | `frappe\.client\.get_value` | 2026-12-13: the program page reads `is_member` from `get_program_details`; the generic API call on the member rows is refused for a learner (frappe v15.130) |

### Merge record — upstream v16.9.0, 2026-12-30

**BASE is now the upstream tag `v16.9.0`** (`e844cab243f2caa3f57227a62c4fe615339c067c`), merged on top of `v16.8.0`: 53 commits,
897 files, 22 conflicts.

| | |
|---|---|
| **What comes** | People on a course or a batch (Editors, Graders), prices per country, a home page for trainers and learners, « Student view », trusted embeds, the lesson quiz bar, and courses built with an AI model through Frappe Flow. |
| **Ours dropped, upstream carries it** | 33 comments « port of upstream hotfix … » on code that is now upstream's word for word, with the markers of the two test files that came with them; `course_is_visible` and the filter of `get_courses` (`can_access_course` and `restrict_to_published` do it); our `normalize` in `blockMount.ts`; our tab « Not yet published » of the courses and the batches (upstream says « Drafts »; the programs keep ours); our button « View as a learner » of a course (upstream offers « Student view » on the same pages); `ProgramDetail.vue`, `exportCourse.ts` and `CourseOverview.vue` are upstream's files again; the two tests skipped on Frappe 15 run. |
| **Ours moved onto upstream's new code** | the block editor's option `lesson` replaces our `lessonName` (`secureVideoBlock.js` reads it); a lesson's column keeps our width for an ordinary lesson, upstream's for a lesson built with AI; the quiz in its window takes upstream's new hints and sign-in helper; `payments.save_address` reads the person's address through upstream's `get_email_address`; the shop's button of a course asks upstream's `actsAsLearner`. |
| **The lesson editor (30 December)** | kept whole: a lesson opened and saved without a change stays as it was. |
| **Carried onto the head of 1 January 2027** | `NewCourseForm.vue` and its test leave with upstream; the band of Nora and its tests moved to `NewCoursePage.vue`. The band's colours are in its own style block and its picture goes through `safeUrl`, as upstream's tests `designTokens` and `urlAttributeSafety` ask. In `fr.po` our words of 31 December win over those prepared with the merge. |
| **AI** | the server calls nobody before a model is set up in Flow. The screens that ask for the key of an outside provider do not show (contracts above, `useAiReady.ts`). `youtube-transcript-api` is a new dependency; it is read when an author adds a video to the material of a course built with AI. |
| **Patches** | `move_instructors_and_evaluators_to_people` and `derive_default_evaluators` add rows and keep the old fields; `move_usd_amounts_to_country_prices` changes prices, and calls an outside rate service, only on a site with `LMS Settings.show_usd_equivalent` ticked; `unbundle_course_certificate` turns a paid certificate into a certificate with an evaluation, and unticks « paid certificate » on a course that is paid itself; `remove_ask_lumi_agent` removes an upstream agent nobody has used. |

### Merge record — upstream `version-15` v15.0.1, 2026-12-11

**BASE is now the upstream tag `v15.0.1`** (`a96387e0a80a29c666a1228d2d2bfa79ad57d5a9`), merged on top of `v15.0.0`: 3 commits, no conflict.

| | |
|---|---|
| **Absorbed upstream** | the payments release read by framework version (`9ee8cfa34`) and the version bump. |
| **Ported by hand from `version-15-hotfix`** | `096b5ed68` (discussion replies and topic titles cleaned), `2f40a77ed` (lesson authoring scoped to the course's authors), `4075b73bc` (state-changing methods accept POST only) with its test, minus the three develop-only names `f531660a6` drops from the test's lists. Each applied without conflict on our tree; the changes sit under contract above. |
| **Ours added to the POST-only rule** | `add_offer_to_cart` and `start_upload` become POST-only; our nine readers (`get_course_categories`, `get_shop_route`, `get_instance_base`, `get_playback_url` and the five video-library calls) and two endpoints opened as a link (`enter`: signed one-time token; `open_instance`: the fiduciary's own session) are named in the upstream test's lists. Callers outside this repository post already (`leave`, `team_progress`, the course drafts of the assistant, the shop page). |
| **Not taken** | the other 158 commits of `version-15-hotfix` (payments, batch and evaluation locking, translations, PWA icon...): they come with the next upstream release. |
| **Migration** | none (no DocType, no patch): a restart is enough. |

### Not-commentable divergences (JSON, binaries) — the checker reads these paths from here

| Path | What diverges | At the merge |
|---|---|---|
| `lms/lms/doctype/lms_course_offer/lms_course_offer.json` | **Added file, no upstream equivalent** (`d3b10e3f`). Child DocType `LMS Course Offer`, `istable: 1`, three fields: `label` (Data, `reqd`, `in_list_view`, `columns: 4`), `months` (Int, `in_list_view`, `columns: 3`, description "0 means permanent access."), `price` (Currency, `reqd`, `in_list_view`, `columns: 3`). Modelled on `Booking Rate`: one access duration and its price, so one Item sells three months / a year / permanent access instead of one article per duration. | Keep whole. ⚠️ it sits inside upstream's `LMS` module folder, so a future upstream module restructure would move it — check `lms/lms/doctype/` after any merge that touches the module layout. |
| `lms/lms/print_format/certificate/certificate.json` | The sentence of the certificate is one translatable string holding the title and the date; upstream glues four pieces and a bare "on", which have no translation and no word order outside English. The title is escaped. Also said in a Jinja comment inside `html`. Test: `lms/lms/test_neoffice_certificate_language.py`. | Keep ours until upstream makes it one string; then take theirs and move the French, German and Italian texts to its msgid. |
| `lms/tests/docperms.json` | One entry added: `Neoffice External Learner` (our DocType, Moderator only). Upstream's snapshot test compares every DocType of the app's modules. | Keep; add an entry for any DocType we add. |
| `package.json` | One key: `scripts.build` no longer runs the frontend build unconditionally. Ours short-circuits when `lms/public/frontend/assets` already exists (unless `FORCE_REBUILD=1`) and moves upstream's command to a new `build:force`. Reason: this branch **commits the built SPA** (`cbb59d03`), and client instances (2 vCPU / 4 GB) OOM on `yarn build`; `bench` calls `yarn build` on every app at install. | Keep ours; re-apply the guard on top of whatever upstream's `build` becomes, and keep `build:force` as the escape hatch. |

### Build artifacts — mark the SOURCE, never the artifact

These are committed **outputs**. Any marker written into them is erased by the next build, so
they are deliberately left unmarked, and the checker skips them because this table is headed `Artifact`, the only
word it reads (a table headed `Path` was ignored: `lms/www/_lms.html` was flagged after every build, 10 October 2026).

| Artifact | Produced by | Source that carries the marker |
|---|---|---|
| `lms/public/frontend/**` (438 files, +10 353 lines) | `yarn build` in `frontend/`, committed by `.github/workflows/build-and-commit-assets.yml` | `frontend/src/**` (marked) and `.gitignore` (marked: the three ignores upstream has are commented out on purpose) |
| `lms/www/lms.html`, `lms/www/_lms.html` | the same vite build — `frontend/vite.config.js` sets `buildConfig.indexHtmlPath: '../lms/www/_lms.html'` | `frontend/vite.config.js` (marked) and `.gitignore` (marked) |
| `frontend/components.d.ts` | `unplugin-vue-components` regenerates it on every dev run and build ("Generated by unplugin-vue-components" header) | the three components it declares: `NeoCockpitBridge.vue`, `NeoCockpitLMSSidebar.vue`, `SecureVideo.vue` — all three carry an added-file marker |
| `lms/locale/fr.po` (+1 812 / −1 413) | `bench update-po-files` + the translation pass | the source strings in the marked files. PO/MO are skipped by the checker by design (RULE #1bis: PO only, never CSV) |

### Hunks a comment cannot reach

| Location | Why unreachable | Where the marker is |
|---|---|---|
| `frontend/src/pages/Lesson.vue` — the three attributes `:lessonName`, `:videos`, `@video-ended` on `<LessonContent>` | a comment between the attributes of an opening tag is not valid markup | the `<!-- //// Neoffice … -->` block immediately above `<LessonContent` (the checker still reports this hunk: it only looks 3 lines up, and the opening tag is longer than that) |
| `lms/plugins.py` — `src="https://www.youtube-nocookie.com/embed/{video_id}"` | the changed line lives inside an f-string literal | the `#////` block above `return f"""` |
| `lms/lms/utils.py` — `def get_course_outline(course: str = None, …)` | the change is in the signature | the `#////` block above the `@frappe.whitelist` decorator |

### Deliberate non-markings

* `lms/lms/doctype/lms_course_offer/__init__.py` — **empty file** (0 bytes), as Frappe requires for
  a DocType package. Nothing to say, nothing to conflict on; left unmarked on purpose.
* `.github/workflows/**` — skipped by the checker (CI is ours by construction). Four workflows are
  entirely ours (`build-frontend.yml`, `fork-markers.yml`, `tests.yml`, `upstream-preview.yml`) and
  `build-and-commit-assets.yml` is modified; upstream also touched that last one since BASE.

### Custom fields — created in code, not by editing upstream JSON

No upstream DocType JSON is modified on this branch. Everything we add to an upstream doctype is a
**Custom Field created at install and at migrate** (`lms/hooks.py` → `after_install` / `after_migrate`),
which is what keeps the merge surface at zero:

| DocType | Fields | Created by |
|---|---|---|
| `LMS Enrollment` | `neoffice_access_section`, `subscription`, `access_from`, `access_valid_till`, `last_grant_invoice` | `lms.lms.neoffice_video.setup_custom_fields` |
| `Item` | `lms_section`, `lms_course`, `lms_access_months` | `lms.lms.neoffice_commerce.setup_custom_fields` |
| `LMS Course` | `neo_shop_section`, `neo_item`, `neo_offers` | idem |
| `LMS Settings` | `neo_website_section`, `neo_show_on_website`, `neo_page_status`, `neo_courses_title`, `neo_courses_intro`, `neo_video_section`, `neo_vod_channel`, `neo_vod_account`, `neo_vod_token`, `neo_sell_via_shop` | idem |
| `Quotation Item`, `Sales Order Item`, `Sales Invoice Item` | `lms_offer`, `lms_months` | `lms.lms.neoffice_commerce.setup_cart_fields` |

### Merge forecast — the 15 source files touched on BOTH sides since BASE

`upstream/develop` changed 534 files since BASE, we changed 481; the intersection is 16, of which
15 are source (the 16th is `.github/workflows/build-and-commit-assets.yml`).

| File | ours | upstream | Expected |
|---|---|---|---|
| `lms/lms/utils.py` | 25+/8− | 417+/50− | ⚠️ **hardest**. Two of our hunks (`frappe.__version__`) sit on lines upstream still writes as `get_frappe_version()`. Upstream's `from frappe.utils import get_frappe_version` **does not resolve on frappe v15** (our fork only has it in `frappe.pulse.utils`) — taking upstream's import would make the whole module fail to import. Keep ours until the fleet runs v16. |
| `frontend/src/pages/Lesson.vue` | 26+/2− | 257+/133− | ⚠️ upstream rewrote large parts. Re-apply the four secure-video touch points by hand (`<LessonContent>` attributes, the import, `trackVideoWatchDuration`, `onSecureVideoEnded`, the third term of the "has a video" test). |
| `lms/lms/permissions.py` | 10+/1− | 106+/8− | ⚠️ upstream reworked access resolution. Our subscription guard inside `resolve_lesson_access` must be re-applied, including the deliberate absence of a `return` in the lapsed branch (`314d9559`). |
| `frontend/src/components/LessonContent.vue` | 29+/1− | 50+/41− | conflict likely on the block list and the props; keep our `{{ SecureVideo` branch **above** the `{{ Video` branch. |
| `frontend/src/index.css` | 23+/0− | 120+/0− | append-only on both sides; keep both. |
| `lms/hooks.py` | 75+/1− | 11+/1− | keep both — our entries are additions to `after_install`, `after_migrate`, `doc_events` and `jinja.methods`, on doctypes upstream never touches. |
| `frontend/src/utils/index.js` | 11+/1− | 15+/12− | the `secureVideo` editor tool and the `lessonName` option; keep both. |
| `frontend/src/utils/video.ts` | 7+/1− | 8+/5− | two one-liners (a macro name in an alternation, a block type in a test); keep both. |
| `frontend/src/components/CourseCardOverlay.vue` | 38+/2− | 8+/4− | keep both; our shop branch must stay **before** upstream's Billing `router-link`. |
| `frontend/vite.config.js` | 9+/0− | 2+/1− | keep our `build` block (sourcemaps off, `target: esnext`) until nothing but CI builds the SPA. |
| `frontend/src/components/Layouts/DesktopLayout.vue` | 4+/3− | 1+/1− | keep ours (NeoCockpit replaces the LMS sidebar). |
| `frontend/src/pages/Courses/CourseOverview.vue` | 3+/0− | 3+/4− | small, keep both. |
| `lms/plugins.py` | 1+/1− | 1+/1− | different lines; both apply cleanly. |
| `lms/lms/doctype/course_lesson/test_save_progress.py` | 5+/2− | 1+/1− | our `frappe.client_cache` v15 guard; drop it once the fleet is on v16. |
| `frontend/components.d.ts` | generated | generated | regenerate, do not merge. |

**No whitespace-only divergence** was found: no source file's diff against BASE disappears under
`git diff -w --ignore-blank-lines`, so there is nothing to "just take upstream" for formatting.
**No whole-file reformat** either — our largest source diff is 75 added lines (`lms/hooks.py`).

## Auto-marked (fork-markers workflow)

- `lms/lms/doctype/neoffice_external_learner/neoffice_external_learner.json` — new DocType `Neoffice External Learner` (added file, no upstream equivalent): instance, e-mail, account, customer, access models, access valid until, enabled, first/last entry fields — backs the signed entry of a customer's employee into the courses via `lms.lms.neoffice_enter.enter`; switching a row off disables the linked account and ends its sessions (69b1b8395 "feat(lms): signed entry of a customer's employee into the courses (door A of the learner / instance plan)")
- `lms/lms/report/neoffice_learner_progress/neoffice_learner_progress.json` — new Script Report `Neoffice Learner Progress` (added file, no upstream equivalent), roles System Manager and Moderator, `ref_doctype` `Neoffice External Learner` — surfaces `lms.lms.neoffice_team.learner_rows` filtered by instance, customer and course, and `team_progress`'s signed per-instance read of its own learners' progress (4c8134ae8 "feat(lms): follow the customers' employees — a progress report for Neoffice, a signed read for each instance")
