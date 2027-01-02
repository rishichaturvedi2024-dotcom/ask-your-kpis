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

- **THESIS:** A race road-book draws the day as a climb and a drop, with the slope printed under every stretch. So does this screen: the graph leads, and the months carry their own change. It refuses the white dashboard of equal cards.
- **OWN-WORLD:** Pine green rail for asking, pale moss ground, white panels, Overpass (drawn from highway signs, already in the project). Lime belongs only to the Ask button. Red belongs only to a fall, leaf green to a rise. Measured is solid on white; the hypothesis alone sits on a tinted, dashed leaf.
- **STORY:** The manager asks in the rail, sees where the line breaks and by how much, then where it moved, then a guess they cannot mistake for a fact. They run the follow-up or ask again.
- **FIRST VIEWPORT:** A 330px pine rail with the name, the data switch, a large question box and a full-width lime Ask button. To its right the answer: the number with its change, and the hypothesis beside it. Then the graph across the full width with the slope strip under the months. Below it, where it moved, the other measures and the follow-up.
- **FORM:** Race stage map, position 4 of 7 grounded directions. seed:64bc5f4fa3bbe911
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"

**Signature:** the slope strip. Under the graph, each step between two months shows its change in percent, tinted by how steep it was. It joins the area under the line and the front line, which stays as it was.
**Kept from the owner:** the graphs and every function. The owner disliked the blue and yellow, the layout and the plainness, and wants the graph noticed first. They said "build everything" after this look was recommended. After using it they asked for the answer first, then the graph.
**Reference sketch:** .impeccable/mocks/decision/stage-profile.html, on the owner's computer only.

## Open decisions
None.
