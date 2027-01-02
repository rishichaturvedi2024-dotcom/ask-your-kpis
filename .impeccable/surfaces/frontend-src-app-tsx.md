---
version: 1
slug: "frontend-src-app-tsx"
primary_target: "frontend/src/App.tsx"
related_targets: []
---

# Answer screen

- **Scope:** the one screen of the app, in every state
- **Mode:** Operate
- **Audience:** a manager with minutes before a meeting, often on a shared screen in a lit room
- **Job:** repeat the number with confidence and know which part is a guess
- **Proof:** the SQL behind every answer, one step away
- **Constraints:** WCAG 2.1 AA; a rise or fall never by colour alone; synthetic or real data said on screen

## Direction contract

- **THESIS:** A weather bulletin separates what was measured from what is forecast. So does this screen. It refuses the white dashboard with a chat bubble.
- **OWN-WORLD:** Deep bulletin blue for the ask band, pale sky for the ground, flat map colour, Overpass at strong weights. Yellow belongs only to the forecast and to what can be pressed. Red belongs only to a fall. Solid means measured; striped means hypothesis.
- **STORY:** The manager sees the number, sees when it broke and where, then reads a guess they cannot mistake for a fact. They run the follow-up or ask again.
- **FIRST VIEWPORT:** Full-width blue band holding the name, data coverage and a large question box with a yellow Ask button. Below on the left, the number at about 104px, its change, and the 13-month line with a front line marking the change. On the right, regions ranked by size of move, then the striped hypothesis, the follow-up and the SQL.
- **FORM:** Weather bulletin, position 3 of 7 grounded directions. seed:4771532a104e2325
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"

**Signature:** the front line, drawn between the baseline month and the focus month. Triangles point down for a fall and up for a rise. It appears only when a real change is being reported.
**Kept from other directions:** importance carried by size on one scale; yellow only where you can act or where it is forecast; one strict column grid.
**Reference sketch:** .impeccable/mocks/decision/assigned.html

## Open decisions
None.
