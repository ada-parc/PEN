# Qualtrics version of the navigator check-in

**Status: proposed (2026-11-09).** A build spec for replacing the stand-in
`demo/checkin.html` with Qualtrics. Nothing here is built yet. Build it by hand
in the university's Qualtrics account; do not drive Qualtrics with browser
automation. Use test codes only (N-000-0) until the IRB exempt determination
is in.

Compared with the Google Forms version (`scripts/google_suite/README.md`),
Qualtrics can redirect after Submit with the answers in the address, so PEN
learns exactly which check-in was recorded. It no longer has to guess from
`?checkin=done`.

## What gets built

| Piece | Where | Holds names? |
|---|---|---|
| Check-in survey | Qualtrics | No: code, module, rating, note |
| Consent survey | Qualtrics (separate project) | Yes |
| Key list (code ↔ name, email) | Restricted university Box/OneDrive folder | Yes |
| Codes and personal links | `scripts/navigator_codes.py` (unchanged) | No |

Keep names out of the check-in survey. The only link between the two sides
is the key list.

## 0. Before building

- [ ] Confirm the university Qualtrics license covers this project.
- [ ] Choose the **owner**: a staff account that will outlast the project. Share
      both surveys with Colin and the client as collaborators (edit + view
      results).
- [ ] Confirm with the IRB that Qualtrics is acceptable for this data.
- [ ] Choose a project contact email for notifications.

## 1. Check-in survey

Project name: `PEN navigator check-in`.

### 1a. Survey Flow (Survey > Survey flow)

Build these elements top to bottom:

1. **Embedded Data**: add two fields, named exactly `code` and `item`, with
   no values. Qualtrics fills them from the link PEN opens
   (`...?code=N-014-9&item=module-02`).
2. **Branch: missing or bad link.** Condition: Embedded Data `code` *Is Empty*
   **or** `item` *Is Empty*. Inside it, add an **End of Survey** element with
   custom options set to show the message:
   > This check-in only works from your PEN link. Please go back to PEN and
   > use the "Check in" button.

   Where the condition menu offers *Matches Regex*, also add `code` *Does Not
   Match Regex* `^N-[0-9]{3}-[0-9]$` to the same OR group. PEN already
   refuses codes with a bad check digit, so this is a second line of defense.
3. **Three Branches for the module label.** Each one: if `item` *Is Equal To*
   `module-01` (then `module-02`, `module-03`), add a **Set Embedded Data**
   element inside it that sets `module_label` to `Module 1` (`Module 2`,
   `Module 3`).
4. **Branch: unknown module.** If `module_label` *Is Empty*, end the survey
   with the same message as step 2.
5. **Block**: `Check-in` (the questions below).
6. **End of Survey** element, with custom options:
   - *Redirect to a URL*:
     ```
     https://ada-parc.github.io/PEN/?checkin=${e://Field/item}&code=${e://Field/code}
     ```
     For local testing, temporarily use `http://localhost:8000/?checkin=...`.

**Flags.** Give every End of Survey element a flag (Customize > response
flag): the two bad-link ends **Screened-Out**, the final redirect **Survey
Complete**. Bad-link visits are still recorded as responses; the flag is how
they are filtered out. Turn on *Show flow IDs* to match the IDs the survey
checker lists.

### 1b. Questions (block `Check-in`)

| # | Type | Text | Settings |
|---|---|---|---|
| Q1 | Text / Graphic | **${e://Field/module_label} check-in**<br>Navigator code: ${e://Field/code}<br>If this code isn't yours, close this page and contact the PEN team. | None |
| Q2 | Multiple choice, single answer, horizontal | How useful did you find the content in this module? | Choices 1 to 5; label 1 "1, Not useful", 5 "5, Very useful"; **Force response**; recode values 1 to 5 |
| Q3 | Text entry, multi-line | Feedback or other thoughts on the content & accessibility of this module: | Optional; add the hint "Optional." |
| Q4+ | To come | The client's remaining check-in questions (not yet written) | Add here |

Check the recode values for Q2 (Question ⚙ > Recode values) so the export
gives 1 to 5 rather than choice positions.

### 1c. Survey options

| Setting | Value | Why |
|---|---|---|
| Responses > *Prevent multiple submissions* | **Off** | It works by browser cookie and would block a navigator's Module 2 check-in after Module 1. Duplicates are handled when counting (section 4). |
| Security > *Anonymize responses* | **On** | Drops IP address and location, so the data is code-only. |
| Responses > *Incomplete survey responses* | **Delete** | Partial responses shouldn't count. |
| *Back button* | Off | One page; nothing to go back to. |
| Survey termination | Handled in Survey Flow (1a) | None |
| Look & feel | PEN brick clay `#9B3A26`; largest font offered; no progress bar | Match the site where Qualtrics allows. |

Then run **Tools > Check survey accessibility** and fix anything it flags.
Preview on a phone too.

### 1d. Publish and copy the link

Publish, then copy the anonymous link
(`https://<univ>.qualtrics.com/jfe/form/SV_xxxxxxxx`). Don't create
individual or contact-list links; PEN builds each navigator's link.

## 2. Wire it to PEN

In `assets/checkin-init.html`, edit `SETTINGS` only:

```js
form: "https://<univ>.qualtrics.com/jfe/form/SV_xxxxxxxx",
fields: { code: "code", item: "item", returnTo: "" },
```

`returnTo` and `noteBox` don't apply to Qualtrics (the redirect is fixed in
the survey, and the note box is Q3). The Google `?checkin=done` fallback can
stay; it's never triggered.

Also change the help text that says progress "stays" to "stays in this
browser" (open item z9).

## 3. Test (local, then live)

Run `scripts/serve_site.py`, set the redirect to `localhost` (step 1a.6), and
use one browser throughout.

- [ ] Open `http://localhost:8000/?nav=N-000-0`. The navigator bar shows.
- [ ] Mark every unit of Module 1 complete. The check-in card appears.
- [ ] "Check in" opens Qualtrics showing "Module 1 check-in" and N-000-0.
- [ ] Submit without a rating. It's refused.
- [ ] Submit with a rating. You're back on PEN, the "recorded" card shows, and
      the bar reads "Checked in 1 of 3".
- [ ] Open the survey link with no `code` or `item`, or with `item=module-09`.
      You get the "only works from your PEN link" message. The response is recorded with the flag Screened-Out (step 1a flags).
- [ ] Check in Module 1 again. A second response is recorded (expected), and
      the counts in section 4 still show it once.
- [ ] Data & Analysis shows `code`, `item`, Q2 (1 to 5), and Q3, with no IP or
      location.
- [ ] Switch the redirect to `https://ada-parc.github.io/PEN/`, deploy the
      `SETTINGS` change, and repeat the first five checks on the live site.
- [ ] Delete all N-000-0 test responses before real use.

## 4. Records and counting

Records live in `PEN records.xlsx`, kept in the restricted UIC Box folder. It
is built by `scripts/records_workbook.py` (see that file's header; the
workbook itself is gitignored because it holds names). The team pastes the
Qualtrics export into its `Check-ins` tab each week and reads `Summary`,
`Dashboard` and `Feedback`.

- **Export**: Data & Analysis > Export & Import > Export data > CSV. Either
  *Use choice text* setting works: the workbook reads the rating as 1 to 5 or
  as the answer words. Columns are found by header name: `ResponseId`, `code`,
  `item`, `Q2`, `Q3`, `EndDate`, `Finished`. The two extra header rows
  Qualtrics adds are skipped automatically.
- **Count rules** (the workbook applies these):
  - A response counts when it has a code on the Roster, a module from 1 to 3
    and a rating, and `Finished` is not False. Bad-link visits, which Qualtrics
    still records, have no rating, so they never count. The end-of-survey flag
    column is not used.
  - One check-in per code and module (the first in the export). Repeats are
    listed as "Repeat, counted once".
  - A navigator's certificate is earned once modules 1, 2 and 3 are all in.
  - Status `Test` (N-000-0 and any fake navigators) is left out of the Summary
    and Feedback. `Withdrawn` navigators keep what they recorded.
  - Codes not on the Roster are flagged on `Summary`, and the Result column on
    `Check-in rows` says why each response did or did not count.
- **Names**: the Roster holds names, so the workbook stays in the restricted
  folder. `Feedback` shows codes only. Never upload the key list to Qualtrics.
- **Time zone**: Qualtrics exports in the account's time zone (America/Denver
  until changed in account settings).

## 5. Consent survey (separate project)

Project name: `PEN navigator consent`. Build it after the consent materials
(d17) are approved.

1. Consent text block (the IRB-approved wording).
2. "Do you agree to take part?" Yes / No, forced response. *No* skips to an end
   message saying they can still use PEN without a code (d11, decliners train
   without a code).
3. Full name (text, required), email (text with email validation, required).
4. Signature: Qualtrics *Signature* question, or typed full name, whichever
   the IRB approves.
5. Survey options: Anonymize responses **on**. It drops IP address and location; names and email are still collected, because they are typed answers. Give only protocol staff access to results.
6. **Notification**: Actions > Email task. On each response where consent = Yes,
   email the project contact "New PEN consent: assign a code".

**Team steps per new navigator:**
take the next unused code from the `navigator_codes.py` CSV, add name, email
and code to the key list, and send the welcome email with the personal link
(`https://ada-parc.github.io/PEN/?nav=<code>`).

**Open (pinned 2026-11-12):** can someone be a navigator, and be paid, if they
decline the research? The 2026-11-04 answer was "decliners train without a
code", which does not say whether they remain navigators. Until the client
(and IRB) answer, the decline message and final consent wording are
placeholders. See `welcome-email.md` for the matching email draft.

**Withdrawal (d12):** mark the person withdrawn in the key list. Their
recorded check-ins are kept, as decided, and no new link is sent.

## 6. Open items this spec depends on

- IRB exempt determination (d4) and approval of Qualtrics as the tool.
- The client's remaining check-in questions (Q4+).
- Consent materials and signature method (d17).
- Account owner and project contact email.
- Check-ins on a new browser (z9): Qualtrics doesn't change this. Status is
  still per browser, and repeat check-ins are absorbed by the count rules.
