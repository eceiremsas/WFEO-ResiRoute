# Submission checklist: WFEO Hackathon 2027, Challenge 4

**Deadline: 12 December 2026, 23:59 UTC** (hackathon page and information kit). That is
13 December 2026, 02:59 in Turkey (TRT, UTC+3). **Internal target: upload complete by
11 December 2026, 21:00 UTC**, which leaves a day of margin.

Sources, accessed 2026-12-08:
[hackathon page](https://worldengineeringday.net/hackathon/) ·
[Challenge 4 page](https://worldengineeringday.net/hackathon/2027-challenge-4/) ·
[information kit (English PDF)](https://drive.google.com/uc?export=download&id=1m5S2dHJeK7frlbzJ6c-nEWQDwMUg9jVp) ·
[Zealous submission page](https://zealous.co/worldfederationofengineeringorganizations/opportunity/wfeo-hackathon-2027/).

> **Unknown until login.** The official pages do not give file formats, size limits, page or word
> limits, a template, video hosting or team-photo specifications. They refer to the Zealous
> submission requirements ("Read the submission requirements on Zealous"), and the information kit
> FAQ says "Submission links and instructions will be provided when the 2027 Hackathon Challenges
> are released". We know of no other limit and set none ourselves. The
> Zealous page shows only "Loading..." to an anonymous client, so we could not read it. **The
> Submission lead must log in, copy the actual form fields and limits into §2, and adjust the files
> before the upload.** Rows marked *TBC (Zealous)* are not official until then.

Owners are roles: **Team lead** (eligible leader, see §1), **Submission lead**, **Video lead**,
**Technical lead**, **Reviewer** (someone who did not write the documents).

## 1. Eligibility (official)

| # | Requirement | Official wording / source | Owner | Done |
|---|---|---|---|---|
| E1 | Team of 3 to 5 participants | "Create a team of 3 to 5 participants" (hackathon page); "Teams consist of 3 to 5 participants" (information kit FAQ) | Team lead | ☑ (checked 2026-12-11) |
| E2 | Leader: **an enrolled engineering student who is under 30 at the time of submission** (our choice, the strictest reading) | The official wordings differ: "must be led by an engineering student" ([hackathon page](https://worldengineeringday.net/hackathon/), "WHO CAN PARTICIPATE?", and its intro); "led by an engineering student or a young engineer (under 30)" (same page, step 2); "led by a young engineer or an engineering student" (information kit FAQ). A leader who is both satisfies all of them. If no member is, e-mail wed@wfeo.org before the deadline | Team lead | ☐ |
| E3 | Members under 18 need a parent/guardian consent form, submitted during application | "Participants under 18 will be required to submit a parental/guardian consent form during the application process" ([hackathon page](https://worldengineeringday.net/hackathon/), FAQ) | Team lead | ☐ |
| E3a | Age of members | The hackathon is "primarily for engineering students and young engineers under 30" ([hackathon page](https://worldengineeringday.net/hackathon/)); the information kit FAQ says "young engineers up to 30 (at the date and time of your submission)". Safest: every member under 30 at submission | Team lead | ☐ |
| E4 | Every member registered (Humanitix registration) | <https://events.humanitix.com/wfeo-hackathon-2027> | Each member | ☑ (all five registered, confirmed by the team 2026-12-12) |
| E5 | Challenge selected: Challenge 4, "Resilient Urban and Territorial Transport Systems" | Challenge 4 page | Submission lead | ☐ |

## 2. Upload items

| # | Item | Requirement | Our file | Owner | Done |
|---|---|---|---|---|---|
| U1 | **Video** | "They must submit a 5-minute video, team photo and written submission" ([hackathon page](https://worldengineeringday.net/hackathon/)). "Videos may be recorded in another language but must include English subtitles" (same page); we narrate in English **and** subtitle anyway. Format, size and hosting (upload or link): *TBC (Zealous)* | Recorded from [VIDEO_SCRIPT.md](VIDEO_SCRIPT.md); subtitles [video_subtitles_en.srt](video_subtitles_en.srt). Export MP4 (H.264/AAC, 1080p) and burn the subtitles in, so they show whatever player the jury uses | Video lead | ☐ |
| U2 | Video length check | **≤ 5:00** including titles and credits; the script is timed to **4:35** to leave margin | — | Reviewer | ☐ |
| U3 | **Team photo** | Required (official). Specifications: *TBC (Zealous)*. WFEO may "use and modify submitted photographs" for promotion, so every person in the photo must agree | JPG, all members visible, neutral background | Team lead | ☐ |
| U4 | **Written submission** | "Written submissions must be in English" ([hackathon page](https://worldengineeringday.net/hackathon/)). Format and page/word limit: *TBC (Zealous)* | A single PDF built from [JURY_BRIEF.md](JURY_BRIEF.md) (first, right after the cover) + [TECHNICAL_DESIGN.md](TECHNICAL_DESIGN.md) + [FEASIBILITY.md](FEASIBILITY.md), with a cover page, team, repository and demo links: `python scripts/build_submission_pdf.py --final` (refuses while a `[TO BE FILLED` placeholder remains; without `--final` it writes a DRAFT). If there is a page limit, cut in this order: (1) TECHNICAL_DESIGN Annex B (architecture and code paths; the repository keeps it); (2) TECHNICAL_DESIGN Annex C (design decisions and existing tools), keeping the rows on scenarios, probabilities and human approval; (3) FEASIBILITY §8 affordability table, keeping its summary paragraph. **Never cut** TECHNICAL_DESIGN §8 Limitations, §10 Use of AI tools, the measured/synthetic labels or the negative measured result (§4.2, Annex D.2 and the executive summary) | Submission lead | ☐ |
| U5 | Technical Design (Challenge 4 output 1) | "A clear engineering design showing how the solution works and its main components" | TECHNICAL_DESIGN.md | Technical lead | ☑ (checked 2026-12-11) |
| U6 | Feasibility Study (output 2) | "technical feasibility, estimated costs, maintenance, and practical implementation" | FEASIBILITY.md §1, §3, §4, §2 | Technical lead | ☑ (checked 2026-12-11) |
| U7 | Small Prototype (output 3) | "A simple physical or digital model showing how the proposed solution works" | Live demo URL + repository URL in the PDF and in the video; also shown in the video | Technical lead | ☑ (checked 2026-12-11) |
| U7a | Turkish proposal | Written submissions must be in English (U4) | **Do not upload** `docs/proposal/ResiRoute_Teknik_Proje_Fikri.pdf` (Turkish) | Submission lead | ☐ |
| U8 | Any extra fields (abstract, team members, country, university) | *TBC (Zealous)* | Prepare a 150-word abstract in advance. Fill the cover blocks at the top of TECHNICAL_DESIGN.md and FEASIBILITY.md (team members and roles, team leader); no `[TO BE FILLED` text may remain in the PDF | Submission lead | ☐ |

## 3. Content checks before upload

| # | Check | Owner | Done |
|---|---|---|---|
| C1 | Result placeholders: `python scripts/fill_results.py --check` reports 0 unresolved (true on 2026-12-09), and the exported PDF and SRT contain no `RESULT:` or `TO BE FILLED` text (search the exported PDF text) | Technical lead | ☑ (checked 2026-12-11) |
| C2 | Preregistration frozen (commit 94a59df, 2026-12-09) before the scoring commit; the freeze commit and SHA-256 are in docs/VALIDATION.md | Technical lead | ☑ |
| C3 | The measured result is stated as negative wherever it appears (executive summary, §4.2, Annex D.2, criteria map, video cues 38–42); no sentence implies the flood ranking is validated | Reviewer | ☑ (checked 2026-12-11) |
| C4 | Every number in the video matches the documents (VIDEO_SCRIPT traceability table) | Reviewer | ☐ |
| C5 | Synthetic / simulated / measured / estimated labels present wherever numbers appear | Reviewer | ☐ |
| C6 | AI rule: nothing "unrealistic" or misleading; no AI-generated imagery, footage or voices in the video; the "Use of AI tools" statement (TECHNICAL_DESIGN §10) is in the PDF and still true | Reviewer | ☐ |
| C7 | Third-party material: "Music, stock footage and other third-party content must be copyright-free or appropriately licensed" ([hackathon page](https://worldengineeringday.net/hackathon/), FAQ). **No music** (team decision, 2026-12-11): narration only, so no track or licence to record. If a rain sound is used, it must be recorded by the team or copyright-free with its licence noted here; news material shown only as cited text cards or with permission | Video lead | ☐ |
| C8 | No personal data of third parties in the video or PDF (no phone numbers, no faces of bystanders) | Reviewer | ☐ |
| C9 | Live demo opens on a clean browser profile; the deep links in JURY_GUIDE.md work | Technical lead | ☑ (checked 2026-12-11) |
| C10 | Repository is public, the README links the submission docs, and the default branch builds in CI | Technical lead | ☑ (checked 2026-12-11) |
| C11 | Cost figures recomputed if the ECB rate moves by more than 5 % from 55.4345 TRY/EUR. Checked 2026-12-11: ECB rate of 10 Dec 2026 is 55.4666 (+0.06 %), no recomputation needed | Submission lead || ☑ |

### 3.1 Measured result: final

The frozen measured run is complete (2026-12-09) and its result, negative on both preregistered
hypotheses, is filled into every document. The fallback wording once kept here for a run not
finished at submission is no longer needed and has been removed.

## 4. Upload day

| # | Step | Owner | Done |
|---|---|---|---|
| D1 | Log in to Zealous with the team lead's account; confirm the form fields match §2 | Submission lead | ☐ |
| D2 | Upload video, photo and PDF; check each preview plays or opens | Submission lead | ☐ |
| D3 | Submit; save the confirmation e-mail or screenshot | Submission lead | ☐ |
| D4 | Tag the repository commit that matches the submission (e.g. `wfeo-2027-submission`) | Technical lead | ☐ |

## 5. Differences between the brief we were given and the official pages

| Topic | Team brief | Official pages | We follow |
|---|---|---|---|
| Event name | "WFEO 2027 engineering competition" | "2027 WFEO Hackathon on Sustainable Transport Engineering" | Official name |
| Team leader | Engineering student or young engineer under 30 | Hackathon page, step 2: "an engineering student or a young engineer (under 30)"; the same page under "WHO CAN PARTICIPATE?": "must be led by an engineering student"; information kit FAQ: "a young engineer or an engineering student", age "up to 30 (at the date and time of your submission)" | Strictest reading: leader an enrolled engineering student, under 30 at submission (E2) |
| Formats and limits | — | Not stated; deferred to Zealous (not readable without login) | To be confirmed (§2) |
| Under-18 members | — | Consent form required | E3 |
| Rights | — | WFEO may use and modify photos, videos and written content | U3 consent |
| Winners | — | Announced 4 March 2027 in Rome | — |
