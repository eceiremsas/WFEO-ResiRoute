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
> limits, or team-photo specifications. They refer to the Zealous submission requirements. The
> Zealous page shows only "Loading..." to an anonymous client, so we could not read it. **The
> Submission lead must log in, copy the actual form fields and limits into §2, and adjust the files
> before 10 December.** Rows marked *TBC (Zealous)* are not official until then.

Owners are roles: **Team lead** (eligible leader, see §1), **Submission lead**, **Video lead**,
**Technical lead**, **Reviewer** (someone who did not write the documents).

## 1. Eligibility (official)

| # | Requirement | Official wording / source | Owner | Done |
|---|---|---|---|---|
| E1 | Team of 3 to 5 participants | "Create a team of 3 to 5 participants" (hackathon page) | Team lead | ☐ |
| E2 | Team led by an engineering student or a young engineer under 30 | "must be led by an engineering student or a young engineer (under 30)" (hackathon page). The information kit FAQ says "up to 30 (at the date and time of your submission)". Check the leader's age against **both** readings | Team lead | ☐ |
| E3 | Members under 18 need a parent/guardian consent form, submitted during application | hackathon page | Team lead | ☐ |
| E4 | Every member registered (Humanitix registration) | <https://events.humanitix.com/wfeo-hackathon-2027> | Each member | ☐ |
| E5 | Challenge selected: Challenge 4, "Resilient Urban and Territorial Transport Systems" | Challenge 4 page | Submission lead | ☐ |

## 2. Upload items

| # | Item | Requirement | Our file | Owner | Done |
|---|---|---|---|---|---|
| U1 | **Video** | 5 minutes (official). English subtitles required if any language other than English is used; we narrate in English **and** subtitle anyway. Format, size and hosting (upload or link): *TBC (Zealous)* | Recorded from [VIDEO_SCRIPT.md](VIDEO_SCRIPT.md); subtitles [video_subtitles_en.srt](video_subtitles_en.srt). Export MP4 (H.264/AAC, 1080p) and burn the subtitles in, so they show whatever player the jury uses | Video lead | ☐ |
| U2 | Video length check | **≤ 5:00** including titles and credits; the script is timed to **4:45** to leave margin | — | Reviewer | ☐ |
| U3 | **Team photo** | Required (official). Specifications: *TBC (Zealous)*. WFEO may "use and modify submitted photographs" for promotion, so every person in the photo must agree | JPG, all members visible, neutral background | Team lead | ☐ |
| U4 | **Written submission** | In English (official). Format and page/word limit: *TBC (Zealous)* | A single PDF built from [TECHNICAL_DESIGN.md](TECHNICAL_DESIGN.md) + [FEASIBILITY.md](FEASIBILITY.md), with a cover page, team, repository and demo links. If there is a page limit, cut in this order: (1) TECHNICAL_DESIGN Appendix A (code paths; the repository keeps it); (2) TECHNICAL_DESIGN §6 trade-offs table, keeping the rows on scenarios, probabilities and human approval; (3) FEASIBILITY §8 affordability table, keeping its summary paragraph. **Never cut** TECHNICAL_DESIGN §10 Limitations, the measured/synthetic labels or the result fallbacks of §3.1 | Submission lead | ☐ |
| U5 | Technical Design (Challenge 4 output 1) | "A clear engineering design showing how the solution works and its main components" | TECHNICAL_DESIGN.md | Technical lead | ☐ |
| U6 | Feasibility Study (output 2) | "technical feasibility, estimated costs, maintenance, and practical implementation" | FEASIBILITY.md §1, §3, §4, §2 | Technical lead | ☐ |
| U7 | Small Prototype (output 3) | "A simple physical or digital model showing how the proposed solution works" | Live demo URL + repository URL in the PDF and in the video; also shown in the video | Technical lead | ☐ |
| U8 | Any extra fields (abstract, team members, country, university) | *TBC (Zealous)* | Prepare a 150-word abstract in advance. Fill the cover blocks at the top of TECHNICAL_DESIGN.md and FEASIBILITY.md (team members and roles, team leader); no `[TO BE FILLED` text may remain in the PDF | Submission lead | ☐ |

## 3. Content checks before upload

| # | Check | Owner | Done |
|---|---|---|---|
| C1 | Every result placeholder is either replaced from `docs/validation/istanbul-oct2026.json` by `python scripts/fill_results.py` (after the freeze commit; never with `--allow-draft`) or the sentence is switched to the "pending" wording of §3.1. Afterwards `python scripts/fill_results.py --check` must report 0 unresolved, and the uploaded PDF and SRT must contain no `RESULT:` text (search the exported PDF text) | Technical lead | ☐ |
| C2 | Preregistration frozen (`network_sha256` and `inputs_sha256` filled), freeze commit recorded in docs/VALIDATION.md **before** the scoring commit | Technical lead | ☐ |
| C3 | If the measured run is not ready: apply every row of §3.1, including the video fallback cues 44–45 (VIDEO_SCRIPT §3) in both narration and SRT | Video lead, Submission lead | ☐ |
| C4 | Every number in the video matches the documents (VIDEO_SCRIPT traceability table) | Reviewer | ☐ |
| C5 | Synthetic / simulated / measured / estimated labels present wherever numbers appear | Reviewer | ☐ |
| C6 | AI rule: nothing "unrealistic" or misleading; no AI-generated imagery, footage or voices in the video; the "Use of AI tools" statement (TECHNICAL_DESIGN §11) is in the PDF and still true | Reviewer | ☐ |
| C7 | Third-party material: music copyright-free (track: [TO BE FILLED BY THE VIDEO LEAD]; licence and URL: [TO BE FILLED]); news material shown only as cited text cards or with permission | Video lead | ☐ |
| C8 | No personal data of third parties in the video or PDF (no phone numbers, no faces of bystanders) | Reviewer | ☐ |
| C9 | Live demo opens on a clean browser profile; the deep links in JURY_GUIDE.md work | Technical lead | ☐ |
| C10 | Repository is public, the README links the submission docs, and the default branch builds in CI | Technical lead | ☐ |
| C11 | Cost figures recomputed if the ECB rate moves by more than 5 % from 55.4345 TRY/EUR | Submission lead | ☐ |

### 3.1 Release fallback for every result placeholder

Use this table only if the frozen measured run is not complete when the PDF and video are
exported. Each row names a sentence that contains a result placeholder and the exact wording that
replaces it. Keep the placeholders in the repository: they are filled later by
`scripts/fill_results.py`, and the result is published whatever it is.

| Location | Replace the sentence (or cell) with |
|---|---|
| TECHNICAL_DESIGN, Executive summary, "Key results" paragraph (up to "…would tie with B1.") | "**Key results: pending.** The preregistered scoring run (primary endpoint: the model's top-1 % recall against a random ranking B0; secondary: against baseline B1) was not complete at submission. Its result will be published in the repository whatever it is. **We expected, before freezing, that the model would tie with B1.**" |
| TECHNICAL_DESIGN, "Measurable impact at a glance", the *Measured* rows with placeholders | "pending (frozen run not complete at submission)" in the *Value* column |
| TECHNICAL_DESIGN, "How to read this document" box, "(preregistration SHA-256 …)" | "(preregistration SHA-256: pending the freeze)" |
| TECHNICAL_DESIGN §8.2, "Status of the scored run: …" | "Status of the scored run: pending." |
| TECHNICAL_DESIGN §8.2, metrics table, every *Result* cell that holds a placeholder | "pending (frozen run not complete at submission)"; keep the rows and the Test E row |
| FEASIBILITY §1, row "Does it beat a no-model baseline?" | "Preregistered measured test (TECHNICAL_DESIGN §8.2): pending" |
| FEASIBILITY §10.4, "The frozen run's verdict on the preregistered hypothesis is …" | "The frozen run's verdict on the preregistered hypothesis is pending." |
| CRITERIA_MAP §1, Feasibility row "Real-event measurement …" | "…; primary endpoint (against B0) and secondary endpoint (against B1): pending" |
| CRITERIA_MAP §2, item 1, "(status of the scored run: …)" and "the frozen run's verdict: …" | "(status of the scored run: pending)" and "the frozen run's verdict: pending." |
| VIDEO_SCRIPT §2 and video_subtitles_en.srt, cues 44–45 | The fallback lines of VIDEO_SCRIPT §3, same timing |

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
| Team leader | Engineering student or young engineer under 30 | Hackathon page: "an engineering student or a young engineer (under 30)". Information kit FAQ: "up to 30 (at the date and time of your submission)". A search-engine summary of the hackathon page says "must be led by an engineering student", but the page text we read says either | Strictest reading: leader under 30 at submission time |
| Formats and limits | — | Not stated; deferred to Zealous (not readable without login) | To be confirmed (§2) |
| Under-18 members | — | Consent form required | E3 |
| Rights | — | WFEO may use and modify photos, videos and written content | U3 consent |
| Winners | — | Announced 4 March 2027 in Rome | — |
