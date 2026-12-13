# Abre Portas: SPEC (functional)

Status: FINAL (functional). Visual/technical design still to be done. Nothing is implemented. Items marked **[CALL]** are my decisions, not yours; please check them.

## 1. Purpose

Help a psychology graduate find an internship (Ano Profissional Júnior) **in or near a city, and/or in an área de atuação**. The list of eligible entities comes from the Ordem dos Psicólogos Portugueses (OPP). The OPP list only has names, so this project enriches each entity with location and contact data.

## 2. Source data

- URL: `https://www.ordemdospsicologos.pt/pt/estagios/entidades` (single page, one `<table class="mainlisting">`, columns `Nº Protocolo`, `Nome`).
- **6,345 entities** (not 7,498: 7,498 is the highest protocol number; gaps are protocols not currently listed).
- 6,345 unique protocol numbers, 6,342 unique names (3 repeated names). The protocol number is the primary key, never the name.
- The OPP list is informational only and does not mean an open vacancy. The site must say so (see 6.5).
- The initial table is generated from the source page by `scripts/sync.py` run on an empty `index.html` (no separate seed script).

## 3. Deliverable

A single static page `index.html`, hosted on GitHub Pages, containing every entity. No backend, no framework, no build step at view time. Vanilla JS and CSS, inline or in two sibling files.

Repo contents (small on purpose): `index.html`, its CSS and JS files, `README.md`, `SPEC.md`, the subagent skill, `scripts/sync.py` (also seeds an empty table), `scripts/check.py` (PR validation), `scripts/test.py`, and the CI workflow under `.github/workflows/`. Exact layout is set in the design doc.

## 4. Data model (one entity)

| # | Column | Type | Notes |
|---|--------|------|-------|
| 1 | Status | emoji | `⬜` NOT-FILLED, `✅` FILLED, `🔄` PENDING RE-RESEARCH, `🔒` PRIVATE INDIVIDUAL |
| 2 | Nº | int | OPP protocol number; also the row id |
| 3 | Nome | text | From OPP; never edited by subagents |
| 4 | Local | text | One name from `lookup/<Distrito>.txt` (município; for Lisboa also its freguesias). The first location (4.4). See 4.2 |
| 5 | Distrito | text | One of `lookup/distritos.txt` (18 distritos plus Açores and Madeira), matched from the Morada; else `<i>desconhecido</i>`. The first location (4.4) |
| 6 | Morada | text | Street address, as found. The first location (4.4) |
| 7 | Áreas | tokens | From the fixed list in 4.1; one or more |
| 8 | Adicional | text | Free text: anything the entity says that the fixed list does not capture |
| 9 | Website | URL | Best effort |
| 10 | E-mail | text | Public contact e-mail: the first location's own, else the first entity-level one (4.4) |
| 11 | Telefone | text | International format `+<country code> <digits>`, spaces allowed (e.g. `+351 212 345 678`). Rendered as a `tel:` link; the label drops a leading `+351 ` (see section 5). The first location's own, else the first entity-level one (4.4) |

### 4.1 Fixed list of áreas de atuação **[CALL: list is my proposal]**

Slug (stored) → label (shown):

- `clinica` → Clínica e da Saúde
- `neuropsicologia` → Neuropsicologia
- `psicoterapia` → Psicoterapia
- `educacao` → Educação
- `organizacoes` → Trabalho, Social e Organizações
- `justica` → Justiça / Forense
- `comunitaria` → Comunitária / Intervenção Social
- `desporto` → Desporto
- `desconhecido` → Desconhecido

Rules:
- At least one value. `desconhecido` is used only when no other area can be determined, and never together with another.
- Stored in the cell as `<i>desconhecido</i>` (italic, same convention as `indisponível`). It is the only áreas value that is not a bare slug. The filter treats it as the slug `desconhecido`.
- Anything that does not fit goes in Adicional, not in a new slug.
- Changing the list later is a deliberate, separate PR touching the whole file.

### 4.2 Missing values

A field the subagent could not find is written as `<i>indisponível</i>`, never left empty. Empty means "not yet researched". Exception: Áreas and Distrito use `<i>desconhecido</i>` instead (same meaning: the subagent could not determine it). Distrito and Local come only from matching the Morada against the `lookup/` lists (Local must be a name in the file of the row's Distrito; no Distrito means no Local). `scripts/check.py` enforces this, for every location in `data-loc` too. The status emoji, not the cell content, says whether research happened.

### 4.3 Status

- `⬜` = nobody has researched this entity.
- `✅` = a subagent researched it, every location it lists, and every field holds either a value or `<i>indisponível</i>` (Áreas: at least one slug or `<i>desconhecido</i>`; Distrito: a value or `<i>desconhecido</i>`).
- A ✅ row with all fields indisponível is valid ("searched, found nothing").
- `🔄` = the row was ✅ and awaits re-research of all its locations (the 🔄 pass, 7.6). Its cells and `data-src` are kept and obey the same rules as a ✅ row; the page shows it like ✅ (popup on the icon, label "A rever localizações"), counts it as filled, and has no filter for it. A 🔄 row always has `data-src` (a ✅ row without sources goes back to ⬜ in the migration, 7.6). Only `refill-entity` / `refill-batch` turn a 🔄 row into ✅ (or 🔒); `fill-entity` never touches one.
- `🔒` = the entity is clearly a private individual (a natural person, not a company, association or public body) with no public business data, so its data is deliberately not published. It counts as done: tooling never re-queries it. A 🔒 row has no `data-src`, the same Nº and Nome rules as any row, and every data cell is `<i>indisponível</i>` or `<i>desconhecido</i>` (as in an empty ✅ row). It is written by `scripts/apply_row.py` from a research JSON with `"private": true`, only when the entity is clearly a person. The page shows 🔒 as its own status ("Pessoa singular: dados não publicados"), neither pending nor filled.

### 4.4 Locations

An entity may work from several places. Each location holds `local`, `distrito`, `morada`, and optionally `telefone`, `email` (only when the entity's page ties them to that address) and `main` (`true` on at most one location, only when the site clearly names a head office, e.g. "Sede"). The entity may also have `telefones` / `emails`: contacts tied to no address.

Locations are ordered: the `main` one first, then by Distrito rank (the order of `lookup/distritos.txt`), ties in source order. The visible cells 4, 5, 6 (Local, Distrito, Morada) hold the **first** location of that order; cells 10, 11 (E-mail, Telefone) hold its own contact, else the first entity-level one. A row with one location and at most one phone and one e-mail needs nothing more. Otherwise the full data goes in the `data-loc` attribute (section 5). `scripts/apply_row.py` is the only writer of both.

## 5. File format (the contract between orchestrator and subagents)

One entity = **one line** in `index.html`, inside the `<tbody>`. Line shape, exact:

```
<tr id="e0001"><td>⬜</td><td>0001</td><td>Centro Doutor João dos Santos - Casa da Praia (IPSS)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td></tr>
```

Filled example:

```
<tr id="e0001"><td>✅</td><td>0001</td><td>Centro Doutor João dos Santos - Casa da Praia (IPSS)</td><td>Cascais</td><td>Lisboa</td><td>Rua X 12, 2750-000 Cascais</td><td>clinica educacao</td><td>Intervenção precoce</td><td>https://example.pt</td><td>geral@example.pt</td><td><i>indisponível</i></td></tr>
```

Rules:
- Eleven `<td>` per row, fixed order as in section 4. Always in the same shape, so a regex or `sed` can replace the whole line.
- Lines are sorted by protocol number and never reordered.
- Text is HTML-escaped (`&amp;`, `&lt;`). Emails and URLs stored as plain text; JS makes them links at render time. Telefone becomes `<a href="tel:+351212345678">212 345 678</a>`: the `href` is the stored number without spaces, the label drops a leading `+351 ` (non-Portuguese numbers show in full).
- Ids are the protocol number zero-padded to **at least** 4 digits (`e0001`, `e9999`, `e10000`); never truncated. Row regex uses `e[0-9]{4,}`.
- Áreas cell: space-separated slugs (not `;`). The UI turns them into chips and a multi-select filter, so the raw token form is never what the user sees **[CALL]**. Chosen because it is the cheapest form to edit and to match with `grep -w`.
- Sources: a ✅ or 🔄 row carries `data-src="URL URL…"` on the `<tr>` (space-separated http(s) URLs, `&` escaped), written by `scripts/apply_row.py` from the research JSON's `sources`. ⬜ and 🔒 rows never have it. The page shows it as a popup on the ✅ / 🔄 icon. On a refill the new sources are added to the old ones.
- Locations: a ✅ or 🔄 row with several locations, phones or e-mails carries `data-loc="…"` on the `<tr>`: HTML-escaped JSON `{"l":[{"local":…,"distrito":…,"morada":…,"telefone":…,"email":…,"main":true}],"t":["+351 …"],"e":["…"]}` (`l`: the locations in the order of 4.4, possibly empty when only extra phones or e-mails were found, then cells 4, 5, 6 are placeholders; `t`, `e`: entity-level phones and e-mails). Absent on a row with one location and at most one phone and one e-mail. `scripts/check.py` requires that cells 4, 5, 6, 10, 11 equal the first location (or the first entity-level contact) and that `data-loc` is present only when needed. ⬜ and 🔒 rows never have it.
- Subagent read: `grep '^<tr id="e0001"[ >]' index.html`.
- Subagent write: replace that one line; touch no other line.
- Orchestrator, refill: `grep -o '^<tr id="e[0-9]*"[^>]*><td>🔄' index.html` lists the rows awaiting re-research (the `[^>]*` allows `data-src` / `data-loc` after the id).
- Orchestrator: `grep -m1 '^<tr id="e[0-9]*"><td>⬜' index.html` (next work), `grep -c '^<tr id="e[0-9]*"><td>⬜' index.html` (remaining). Rows flagged `data-removed="1"` have an attribute after the id, so these patterns skip them.

## 6. The page

### 6.1 Table
All 11 columns shown. **Sortable columns: Estado, Nº, Nome, Local, Distrito, Áreas only**; the others (Morada, Adicional, Website, E-mail, Telefone) are not sortable. Header click sorts (asc/desc, toggling), numeric sort for Nº, locale-aware sort (pt) for text, first área label for Áreas. `indisponível`, `desconhecido` and empty cells sort last in both directions.

### 6.2 Filters
- Status: All / ✅ / ⬜ / 🔒 (default: **All**). 🔄 has no entry of its own and counts as ✅.
- Filters exist **only** on Nome, Local, Áreas (plus Distrito, see below). All other columns are neither sortable nor filterable.
- Nome: text "contains" box, accent- and case-insensitive.
- Local: exact-match dropdown of the locais present.
- Áreas: multi-select; **any-of** semantics only (an entity matches if it has at least one selected área). No all-of toggle.
- Distrito: exact-match dropdown; an entity matches if **any** of its locations is in that Distrito (likewise Local) **[CALL: added, since district is the "near" mechanism; drop it if you disagree]**.
- Filters combine with AND. A "clear all" button, and a visible "N of 6,345 shown" count.
- Filter and sort state is kept in the URL hash so a view can be shared and bookmarked.

### 6.3 Near a city and locations on the page
v1: "near" means same city or same district, for any location of the entity. Distrito is best effort (often `<i>desconhecido</i>`), so a district filter will miss entities with unknown district; the Local filter remains the reliable one. Distance search is **out of scope** for v1 (see 9).

The page is district-aware. With a Local or Distrito chosen, that place's locations come first (then the rest in the order of 4.4); the row shows the first one's Local, Morada and contact, and the first phone and e-mail get a "(recomendado)" tag (with a `?` explanation) only when the entity has more than one phone (resp. e-mail) and they belong to the chosen place's location, or, with nothing chosen, to the `main` one. Entity-level phones are ordered by their landline prefix (`lookup/prefixos.txt`, ANACOM geographic ranges) against the chosen Distrito, then by Distrito rank, then mobiles in source order. The Distrito cell reads `Lisboa`; `Lisboa, Porto, Faro +3` (first 3 districts of 2 to 8); `Por todo o país (9 distritos)`; or, with a Distrito chosen, `D (+N)`; its tooltip lists all. A row with more than one location (or extra contacts) has one expand button, "Outras localizações" ("Todas as localizações" for 9+ districts), listing every location with its own contact. CSV export has one line per entity plus a `Distritos` column; copying list e-mails copies one e-mail per entity.

### 6.4 Performance
6,345 rows in one DOM table must stay responsive. Rendering is by filtered slice (virtual or paged, 50 rows per page) **[CALL]**; the raw rows stay in the HTML so `grep` works and the page works without JS for reading.

### 6.5 Disclaimers
A visible note: the list is from OPP, informational, and does not imply a vacancy; data is gathered automatically and may be wrong; link to the OPP source page and to the entity's own site.

### 6.6 Accessibility
Real `<table>` with `<th scope="col">`, keyboard-operable sort, labels on all filter inputs, status conveyed by emoji **and** an accessible text (`title`/`aria-label`: "Preenchido" / "Por preencher" / "Pessoa singular: dados não publicados").

### 6.7 Custom lists
Visitors can group entities into named lists (e.g. "Candidaturas"). Lists are personal and live only in the browser (`localStorage` key `iq-lists`: a JSON array of `[name, [[entityId, note], ...]]`); there is no backend.
- Tabs above the table: `Todas` plus one tab per list with a count, and `+ Nova lista`. A tab is a filter (`l=<name>` in the hash), so sort, filters and paging keep working. Inside a list every member shows, filled or not (the Estado and "Excluir sem informação" filters are ignored there).
- The ☆/★ button on each card (in the Nº cell, right after the 🚩 report button and in the same flat style) opens a small dropdown list right under it, with one checkbox per list and a field to create a list (only one is open at a time; Esc, a second click on the ★ or a click elsewhere closes it). Inside a list the card also gets ✕ (remove from this list) and a multi-line note (Enter is a new line) that ends before the contact column and is saved as you type. A green ✓ appears in its corner and fades once the browser has stored it; if storage is blocked or full a red ⚠ stays instead. Notes are per list: in a list only that list's note shows; in "Todas" every entity that is in a list shows one labelled note per list it is in (so one appears as soon as you add it). Removing an entity from a list deletes that note, so doing it (✕ or unticking in the menu) asks for confirmation when the note has text.
- List actions: copy the e-mails (deduplicated, `; `-separated), download a CSV (`;`-separated, UTF-8 with BOM, cells starting with `= + - @` prefixed with `'`), copy a share link, delete the list. There is deliberately no `mailto:` export.
- A share link carries only entity ids: `#share=<name>:<id>,<id>` (4+ digit protocol numbers). Opening one shows a banner with Guardar/Ignorar; nothing is stored until the visitor accepts. Notes are not shared.
- Backup: one button pair exports lists, entity statuses and custom entries (6.8) as one JSON file `{listas, estados, proprias}` and imports it (lists merged into existing lists; per entity the newest status wins). Old lists-only files (a bare array) still import. "Copiar link para outro dispositivo" puts `{listas, estados}`, without custom entries, in `#copia=<json>`; opening it merges it the same way and the param is dropped from the URL. Imports and links are validated: unknown ids and blank names are dropped, names and notes are length-capped.

### 6.8 Custom entries
Visitors can add entities the OPP list does not have, to track applications to them. They live only in the browser (`localStorage` key `iq-custom`: an array of `{id, criado, editado, nome, local, distrito, morada, areas, adicional, website, email, telefone}`). Only `nome` is required. `id` is `c` plus 5 digits and is never reused (`iq-custom-last` keeps the highest given out); `criado` / `editado` are ms timestamps. An unreadable stored value is copied to `iq-custom-bad`.
- Each becomes a row with the same 11 cells as an OPP row, so filters, sorting, cards, follow-up status, lists, notes and CSV work the same. It has a "✏️ Minha" badge, sorts first by Nº ascending, and has edit and delete buttons instead of 🚩. Deleting asks first and also removes its status, list memberships and notes.
- The Estado filter and "Excluir sem informação" never hide one. The "Adicionadas por mim" tab (`minhas=1`, shown once there is an entry) lists only them. "+ Adicionar entidade" opens the form.
- An open tab reloads lists, statuses and entries when another tab saves them.
- Only the export file carries them. Share links and the device link leave them (and their notes and statuses) out and say so; `c` ids and entries in an opened link are ignored.
- Import: the same `criado` is the same entry (the newer `editado` wins, the local id stays); otherwise it is a new one, with the next free id if its own is taken. The file's notes, memberships and statuses follow it; a `c` id without its entry in the file is dropped. Without `criado`, id and name must both match.

## 7. Workflow

### 7.1 Orchestrator (a Claude session, not part of the site)
1. `grep -m1 '^<tr id="e[0-9]*"><td>⬜' index.html` → pick the next entity (or N entities for N parallel subagents).
2. Spawn one subagent per entity, giving it only the protocol number.
3. Subagent opens one PR. The orchestrator never edits `index.html` itself.
4. A human reviews and merges, except batch and sync PRs (`feat/fill-batch-*`, `feat/refill-batch-*`, `feat/sync-entities-*`) that touch only `index.html`: CI merges those once the checks pass (7.6).

### 7.2 Subagent (skill to be written later)
1. Read its line with `grep`.
2. Research by web search using the entity name (and city if present), preferring the entity's own site.
3. Rewrite only its own line per section 5, set status ✅.
4. Branch name `feat/e0001-fill` style, per the user's global git rules: new worktree, conventional commit, push, `gh pr create`, report the PR URL. No `--no-verify`, no signing bypass, no co-author trailers.
5. One entity per PR. Diff must be exactly one changed line.

### 7.3 Merge conflicts
Neighbouring-line PRs can conflict. A CI check (see 7.4) plus rebase resolves them; a batch is one branch with one commit per entity, applied in order by the orchestrator, so entities in the same batch never conflict.

### 7.4 CI check on every PR **[CALL]**
A small script that fails the PR if:
- any line of `index.html` other than an entity row changed, or an entity row changed other than by filling it (one PR may fill several entities, one commit each);
- the line does not match the section 5 shape (11 cells, valid status, valid áreas slugs, or exactly `<i>desconhecido</i>` alone);
- a ✅ or 🔄 row contains an empty cell;
- a row has an invalid `data-loc` (4.4, 5);
- a 🔒 row has `data-src`, or a data cell that is not `<i>indisponível</i>` / `<i>desconhecido</i>`;
- a URL does not start with `http://` or `https://`, an e-mail is not shaped like one, or a phone does not match `+<country code> <digits>`.

### 7.5 Syncing new entities from OPP **[CALL]**

Command: `scripts/sync.py` (Python stdlib, no deps). The orchestrator runs it, then opens **one sync PR**. This is the only PR allowed to change more than one entity line, and it may only add or flag lines, never fill them.

- Last known id: `grep -o '<tr id="e[0-9]*"' index.html | tail -1`. Printed as information.
- Real comparison is by **set of ids**, not only the max id. OPP ids have gaps and a new entity could in principle appear below the current max.
- Fetch the OPP page, parse as in section 2, then:
  - **New id** (in OPP, not in `index.html`): insert a `⬜` row in sorted position, name from OPP.
  - **Removed id** (in `index.html`, gone from OPP): do not delete. Add the attribute `data-removed="1"` to the `<tr>`; the page shows a "removed from OPP" badge and hides it by default behind a filter. The report lists it for a human.
  - **Renamed id** (same id, different name): do not edit. Report only; a human decides.
- Output: a short report (`+N new`, `-N removed`, `~N renamed`, last id before/after). No changes and no PR if all three are zero.
- Idempotent: running it twice in a row changes nothing the second time.
- CI check 7.4 gets a sync-PR mode: only new `⬜` rows, or `data-removed` added, nothing else.
- Cadence: manual for v1. A scheduled run is a non-goal for now.

### 7.6 Re-research (🔄) and migration **[CALL]**
Adding locations (4.4) left every old ✅ row with one place. A one-off migration commit therefore turns every ✅ row **with** `data-src` into 🔄 (status cell only; cells and sources kept) and every ✅ row **without** `data-src` back into ⬜ with all data cells emptied; `scripts/check.py --diff` accepts exactly those two shapes (never on a batch branch). New work follows two paths, mirrored on purpose:

- `fill-batch` / `fill-entity` take ⬜ rows. The subagent researches **every location** the entity lists (no cap; opening pages is not a search) and writes the JSON `locations` (+ `telefones`, `emails`, `areas`, `adicional`, `website`, `sources`); `scripts/apply_row.py` still accepts the old flat `local`/`distrito`/`morada`/`telefone`/`email` keys as one location.
- `refill-batch` / `refill-entity` take 🔄 rows, same contract and JSON. The subagent reads the row and its `data-src` / `data-loc`, opens the sources first and follows them to the entity's locations page; it searches only when they lead nowhere. Existing values stay unless a page contradicts them; for locations, a new one matching an old one on (Local, Distrito) takes the old Morada, telefone and e-mail it lacks, and old locations with no match are kept, which holds that entity out of the batch PR and puts it in a separate ⚠️ review PR (`feat/refill-batch-<stamp>-review`) that CI does not auto-merge; the next refill run skips ids already in an open refill PR (to drop one, name `locations` in `cleared` and list every location to keep); a dead link or an unconfirmed value is not a contradiction. A field emptied on purpose is named in the JSON's `cleared` list with the reason in the report, otherwise `apply_row.py` keeps the old value. Row goes 🔄 → ✅ (or 🔒). `refill-batch` applies with `scripts/apply_batch.py --refill` (commit `feat(data): refill eID`), one commit per entity, one PR on `feat/refill-batch-<stamp>`.
- Both kinds of batch PR (`feat/fill-batch-*`, `feat/refill-batch-*`), and the sync PR (`feat/sync-entities-*`, skill `sync-entities`), may only touch `index.html` and merge themselves once the CI checks pass. 🔄 rows are the queue, so a refill is resumable.

## 8. Quality

- `scripts/sync.py` is deterministic: running it twice yields byte-identical output.
- Seed check: 6,345 rows, ids unique, all start `⬜`.
- Sync check: against a fixture, one new id is inserted in sorted position, one removed id is flagged not deleted, a second run is a no-op.
- Page check: opens with no console errors; sorting and filtering produce the expected counts on a small fixture.
- No test frameworks beyond what the checks above need.

## 9. Non-goals (v1)

- Distance or map search ("near city").
- Vacancy tracking, application status, or notifications.
- Editing from the page.
- Re-verifying ✅ entities beyond the one-off 🔄 pass (7.6); a staleness mechanism.
- Scraping behind logins or contacting entities.

## 10. Resolved questions

1. Áreas list in 4.1: approved.
2. District: added as a best-effort column (only if clearly on the entity's page, else `<i>desconhecido</i>`).
3. Filters: only Nome, Cidade, Áreas (plus my Distrito dropdown, to be confirmed).

## 11. Confirmed

- Distrito dropdown filter (6.2): confirmed.
- Repo `intern-quest`, GitHub Pages served from the `main` branch root: confirmed.
