---
name: Ask Your KPIs
description: A race stage map for monthly numbers. The answer first, then the graph. Solid is measured, dashed is a guess.
colors:
  pine: "#12382c"
  pine-deep: "#0b261d"
  pine-hover: "#1d4d3d"
  pine-line: "#7fa393"
  moss: "#e6eee2"
  moss-deep: "#cfdcc9"
  meadow: "#d9e9d2"
  contour: "#c9d6c4"
  ink: "#10241c"
  ink-soft: "#455a4f"
  lime: "#c6ee5c"
  lime-pale: "#daf78f"
  lime-press: "#aed63f"
  fall: "#c4222f"
  fall-text: "#a81a27"
  fall-area: "#f3c9c6"
  rise: "#2b764e"
  rise-text: "#1f5f3d"
  rise-area: "#a9d3a0"
  leaf: "#fff1d6"
  leaf-edge: "#a86200"
  white: "#ffffff"
typography:
  display:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "5.5rem"
    fontWeight: 900
    lineHeight: 1.05
    letterSpacing: "-0.03em"
  wordmark:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 900
    lineHeight: 1.1
  prompt:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 700
    lineHeight: 1.25
  lead:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.375rem"
    fontWeight: 700
    lineHeight: 1.3
  question:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.3125rem"
    fontWeight: 400
    lineHeight: 1.35
  title:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: 1.3
  body:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.45
  small:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.45
  strip:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 700
  code:
    fontFamily: "Overpass Mono, ui-monospace, Consolas, monospace"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
rounded:
  control: "8px"
  panel: "10px"
spacing:
  gap: "18px"
  panel: "22px"
  page: "32px"
components:
  button-ask:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    height: "54px"
  button-ask-hover:
    backgroundColor: "{colors.lime-pale}"
  button:
    backgroundColor: "{colors.pine}"
    textColor: "{colors.white}"
    rounded: "{rounded.control}"
    height: "48px"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
  rail:
    backgroundColor: "{colors.pine}"
    textColor: "{colors.white}"
    width: "330px"
  panel:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "20px 22px"
  hypothesis:
    backgroundColor: "{colors.leaf}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "18px 20px"
---

# Design System: Ask Your KPIs

## Overview

**Creative North Star: "The Stage Profile"**

A bike race prints each day as a climb and a drop, with the slope written under every stretch. This
app draws a monthly number the same way. The answer comes first: the number, with the reason beside
it. The graph stands right below, at full width. The pine rail on the left is for asking.

The owner asked for new colours, a new layout and more character, and for the graphs to stay.

## Colors

- **Pine** is the rail, the trend line and ordinary buttons.
- **Moss** is the ground. **White** is a panel that holds something measured.
- **Lime** is the Ask button and nothing else.
- **Fall red** and **rise green** mean a direction, never good or bad.
- **Leaf** is the cream ground of a hypothesis and nothing else.

### Named Rules

**The Leaf Rule.** Only a hypothesis is cream with a dashed edge. A guess must never look like a fact.

**The Two Signs Rule.** A rise or a fall is never shown by colour alone. A triangle, a word, or a plus
or minus sign stands beside it.

**The One Lime Rule.** If a second thing on the screen is lime, one of them is wrong.

## Typography

One family does all the work. Overpass was drawn from highway signs, and it ships with the app.
Overpass Mono is for SQL only. Importance comes from size and weight: the figure is 5.5rem at most and
shrinks to stay on one line. Figures are tabular. Prose stops at 62 characters.

## Layout

- **Wide (above 1340px):** a 330px rail that stays in place. The number and the
  hypothesis share the first row. The graph has the full width below them. Then come the regions and the
  other measures, with the follow-up beside them.
- **1001 to 1340px:** a 290px rail. Below the graph, everything takes the full width.
- **Up to 1000px:** the rail becomes a band on top, without the example questions.
- **Up to 700px:** one column.

Panels never hold other panels. Pages without a graph show a landscape at the bottom. It has no axis
and no months, so nobody reads it as data.

## Elevation & Depth

Flat. Depth comes from pine, moss and white. There are no shadows.

## Shapes

Controls have 8px corners and panels 10px. The strip, the flag and the area under the line have square
corners, like print. Solid triangles always mean a direction, so a disclosure uses a drawn chevron.

## Components

- **Slope strip (the signature).** Each step between two months prints its change under the line, in
  percent, or in points for a rate. The tint has three strengths: under 1%, under 5%, and 5% or more.
  Either all steps show their figure or none does. A missing month leaves a gap. The same changes are in
  the tooltip and in the table of monthly figures.
- **Front line.** It stands between two neighbouring months, with triangles in the direction of the
  change and a flag. The flag is left out when it would cover the line. Months that are further apart
  get a bracket over the whole stretch.
- **Area.** Meadow under the line, red or green between the two compared months. The caption says where
  the scale starts.
- **Region bars.** Each bar is measured against the largest move. In a narrow panel it takes its own line.
- **Data switch.** Two radio buttons drawn as one control. The chosen half is white.
- **Buttons.** At least 44px high. Hover and press change the ground only, in 150ms.
- **Focus.** A 3px ring, ink on light grounds and white on pine.

## Do's and Don'ts

### Do:

- **Do** give the answer first, then the graph, and keep the graph the largest thing.
- **Do** say on the screen whether the data is synthetic or real.
- **Do** round on the page exactly as `backend/display.py` does.
- **Do** keep the one motion, the line drawing itself in 700ms, and drop it for reduced motion.

### Don't:

- **Don't** put a measured figure on the leaf, or a guess on white.
- **Don't** use lime, fall red or rise green for decoration.
- **Don't** let an answer appear without its comparison and its scale note.
- **Don't** load a font, a script or an image from another site.
