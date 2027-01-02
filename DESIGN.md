---
name: Ask Your KPIs
description: A weather bulletin for monthly numbers. Solid is measured, striped is a guess.
colors:
  bulletin-blue: "#0b3c8c"
  usual-blue: "#7f9fd0"
  sky: "#dceaf6"
  sky-deep: "#c3d9ec"
  isobar: "#a9c4de"
  ink: "#0a1f44"
  ink-soft: "#33496f"
  placeholder: "#51658a"
  forecast-yellow: "#ffd21f"
  yellow-press: "#f2bd00"
  yellow-pale: "#ffe98a"
  fall-red: "#c8102e"
  fall-red-text: "#a80d24"
  white: "#ffffff"
typography:
  display:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "6.5rem"
    fontWeight: 900
    lineHeight: 1.1
    letterSpacing: "-0.03em"
  figure:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "3.5rem"
    fontWeight: 900
    lineHeight: 1.1
  headline:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "2.5rem"
    fontWeight: 700
    lineHeight: 1.15
  prompt:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 700
    lineHeight: 1.25
  wordmark:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 900
    lineHeight: 1.45
  change:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 400
    lineHeight: 1.3
  lead:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.375rem"
    fontWeight: 700
    lineHeight: 1.3
  question:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.375rem"
    fontWeight: 400
    lineHeight: 1.4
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
  button:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 700
    lineHeight: 1.2
  small:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.45
  chart-label:
    fontFamily: "Overpass, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
  code:
    fontFamily: "Overpass Mono, ui-monospace, Consolas, monospace"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
rounded:
  bar: "2px"
  inner: "4px"
  control: "6px"
  frame: "8px"
spacing:
  pad-wide: "56px"
  pad-medium: "32px"
  pad-narrow: "16px"
  column-gap: "56px"
  row-gap: "36px"
  side-gap: "22px"
  control-gap: "12px"
components:
  button-primary:
    backgroundColor: "{colors.forecast-yellow}"
    textColor: "{colors.ink}"
    typography: "{typography.button}"
    rounded: "{rounded.control}"
    padding: "10px 24px"
    height: "48px"
  button-primary-hover:
    backgroundColor: "{colors.yellow-pale}"
  button-primary-active:
    backgroundColor: "{colors.yellow-press}"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    typography: "{typography.button}"
    rounded: "{rounded.control}"
    padding: "10px 24px"
    height: "48px"
  button-quiet-hover:
    backgroundColor: "{colors.white}"
  button-quiet-active:
    backgroundColor: "{colors.sky-deep}"
  ask-band:
    backgroundColor: "{colors.bulletin-blue}"
    textColor: "{colors.white}"
  question-box:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    typography: "{typography.question}"
    rounded: "{rounded.control}"
    padding: "16px 20px"
  arrow-tile:
    backgroundColor: "{colors.forecast-yellow}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    size: "48px"
  hypothesis-frame:
    backgroundColor: "{colors.forecast-yellow}"
    rounded: "{rounded.frame}"
    padding: "12px"
  hypothesis-panel:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.inner}"
    padding: "16px 20px"
  region-bar:
    backgroundColor: "{colors.bulletin-blue}"
    rounded: "{rounded.bar}"
    height: "16px"
  region-bar-down:
    backgroundColor: "{colors.fall-red}"
  notice:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "14px 18px"
  sql-block:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    typography: "{typography.code}"
    rounded: "{rounded.control}"
    padding: "14px 16px"
  chart-tip:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.white}"
    rounded: "{rounded.inner}"
    padding: "6px 12px"
---

# Design System: Ask Your KPIs

## Overview

**Creative North Star: "The Weather Bulletin"**

A weather bulletin separates what was measured from what is forecast. This screen does the same. Measured figures are solid. A hypothesis sits inside a striped yellow frame. The reader can tell them apart before reading a word.

The screen has a deep blue band on top and a pale sky ground below. Colour is flat, like a printed map. The type is Overpass, with very heavy figures. One number is far larger than everything else. There are no shadows, no photos and no decoration.

The mood is calm and direct. The screen must work on a shared display in a lit room. It is not a white dashboard, and it is not a chat.

**Key Characteristics:**

- One blue band, one pale ground, flat colour.
- One very large number, then its change in words.
- Solid for measured, striped for hypothesis.
- Triangles for direction: down for a fall, up for a rise.
- Thin rules between rows instead of cards.
- Yellow for actions and for the hypothesis.

## Colors

Blue and sky set the ground. Yellow and red are signals, each with a fixed job.

### Primary

- **Bulletin Blue** (#0b3c8c): the ask band, the trend line, rise marks, rise bars, the solid sample in the key and the elapsed-time fill.

### Secondary

- **Forecast Yellow** (#ffd21f): filled buttons, arrow tiles and the dark half of the hypothesis stripe.
- **Pale Yellow** (#ffe98a): the light half of the stripe, and the hover state of buttons and arrow tiles.
- **Pressed Yellow** (#f2bd00): the active state of filled buttons.

### Tertiary

- **Fall Red** (#c8102e): shapes that show a fall. Triangles, bars, the front line and the focus dot.
- **Fall Red for Text** (#a80d24): the words of a fall in the change line. It is darker so that it reads well on sky.

### Neutral

- **Sky** (#dceaf6): the page ground, and the halo behind the front label.
- **Deep Sky** (#c3d9ec): the empty ruler track and the active state of quiet buttons.
- **Isobar** (#a9c4de): row rules and chart gridlines.
- **Usual Blue** (#7f9fd0): the usual waiting range on the loading ruler. It has no other use.
- **Ink** (#0a1f44): text, outlines, the focus ring and the chart tip.
- **Soft Ink** (#33496f): small notes, the footer, from-to figures and the chart axis.
- **Placeholder** (#51658a): placeholder text in the question box only.
- **White** (#ffffff): the question box, the hypothesis panel, SQL blocks, notices, and text on the band.

### Named Rules

**The Solid and Striped Rule.** Solid means measured. Striped means hypothesis. Nothing else may use the stripe, except the key that explains it.

**The Two Jobs of Yellow Rule.** On the page, yellow marks a main action or the hypothesis. It never marks a rise, a warning or a measured figure. Selected text in the band and the favicon also use it.

**The Red Means Fall Rule.** Red marks a fall and nothing else. Errors use ink and white. Red describes direction, not good or bad: a rise in churned customers is blue.

**The Never Colour Alone Rule.** Every rise or fall has a triangle as well as a colour. Screen readers get the word "Up" or "Down".

## Typography

**Display Font:** Overpass (with system-ui, sans-serif)
**Body Font:** Overpass (with system-ui, sans-serif)
**Label/Mono Font:** Overpass Mono (with ui-monospace, Consolas, monospace)

Overpass comes from road-sign lettering, so it is plain and clear at a distance. The build loads weights 400, 600, 700 and 900, and Overpass Mono at 400. The fonts ship with the app. Figures are tabular everywhere.

### Hierarchy

- **Display** (900, 6.5rem, 1.1, -0.03em): the answer. It shrinks to fit its column and stays on one line, down to 2.5rem.
- **Figure** (900, 3.5rem, 1.1): elapsed seconds while loading. The words beside it are 1.5rem.
- **Headline** (700, 2.5rem, 1.15): the title of a problem screen. 1.75rem at 640px and below.
- **Prompt** (700, 1.75rem, 1.25): example questions on the empty screen. 1.25rem at 640px and below, 1.125rem in the side column.
- **Wordmark** (900, 1.5rem): the product name in the band.
- **Change** (400, 1.5rem, 1.3): the line under the number. The change itself is bold. 1.1875rem at 640px and below.
- **Lead** (700, 1.375rem, 1.3): the first heading of each view.
- **Question** (400, 1.375rem, 1.4): text in the question box. 1.1875rem at 640px and below.
- **Title** (700, 1.25rem, 1.3): section headings. The same size at weight 400 is used for the main message of a problem or not-covered screen.
- **Body** (400, 1.0625rem, 1.45): everything else. Prose stops at 62 characters wide. Sub-headings use this size at 700.
- **Small** (400, 0.9375rem, 1.45): notes, sources and limits, in Soft Ink.
- **Chart label** (400, 0.875rem): axis text. Compared months are 700. The front label is 1rem at 700.
- **Code** (400, 0.9375rem, 1.5): SQL only.

Weight 600 marks the follow-up question, disclosure links and the notes under the question box.

### Named Rules

**The One Big Number Rule.** One view has at most one figure in weight 900 above 3rem. If no number was calculated, none is shown.

**The Sentence Case Rule.** Headings, buttons and labels use sentence case. No text is set in capitals for style.

## Layout

The band and the page share one centred container, up to 1600px wide. Side padding is 56px, then 32px at 1080px and below, then 16px at 640px and below.

The page has two columns in a 1.9 to 1 ratio. The column gap is 56px and the row gap is 36px. The left column holds the number, the chart and the table. The right column holds regions, hypothesis, follow-up and SQL, 22px apart. The right column spans both rows, so the table follows the chart directly.

At 1080px and below there is one column. The order is number, chart, regions, hypothesis, follow-up, SQL, table. At 640px and below the Ask button moves under the question box and takes the full width.

Problem screens use one column and no grid. The chart is 300px high, or 250px when it is narrower than 480px.

## Elevation & Depth

There are no shadows. Depth is flat. White panels sit on the sky ground, and the blue band sits above it. Rows are split by 1px Isobar rules. The chart tip is the only layer that floats, and it is solid ink.

**The Flat Map Rule.** Separate things with flat colour, a thin rule or space. Never use a shadow or a blur. The only gradient is the hard-edged hypothesis stripe.

## Shapes

Corners are slightly rounded: 2px for bars and tracks, 4px for the hypothesis panel and chart tip, 6px for controls, notices and SQL, and 8px for the hypothesis frame. There are no pills.

Lines have set weights. Row rules, gridlines and the axis are 1px. Quiet buttons and notices have a 2px ink outline. The front line is 3px. The trend line is 5px with round joins.

The solid triangle is the main form. It is drawn as SVG and points down or up. Disclosure links use a drawn open chevron instead, so a solid triangle always means a change.

## Components

### Buttons

Solid and plain. They look pressable without an effect.

- **Shape:** 6px corners, at least 48px high. Copy SQL is smaller, at 44px.
- **Primary:** yellow with bold ink text and 10px 24px padding. The Ask button uses 36px side padding and 1.125rem text.
- **Quiet:** transparent with a 2px ink outline. Used for Cancel and Copy SQL.
- **Hover:** primary goes pale yellow. Quiet goes white.
- **Active:** primary goes pressed yellow. Quiet goes deep sky.
- **Transition:** background colour only, 150ms ease-out. Off with reduced motion.
- **Focus:** a 3px ink outline with a 3px offset. The outline is white inside the band.
- **Disabled:** there is no disabled style. An action that cannot be used is removed, and a sentence says why.

### Question box

- **Style:** white, no border, 6px corners, 16px 20px padding. It grows with the text, up to 40% of the screen height.
- **Error:** a sentence in white at weight 600 appears below the box. The box does not change colour.
- **Count:** the character count shows from 400 of 500 characters.

### Data switch

- **Style:** two halves of one control beside the name, 44px high, with a 2px usual-blue outline and 6px corners. The chosen half is white with ink text, the other is blue with white text. Yellow is for asking, so the switch does not use it.
- **Behaviour:** two radio buttons. The arrow keys change the choice. The line with the kind of data and its months stands at the far end, or below on a narrow screen, so nothing moves when it changes.
- **Hover:** the other half goes one step lighter.
- **Focus:** a 3px white outline around the chosen half.
- **Phone:** the full width, under the name.

### Example questions

Full-width rows between Isobar rules. Each has bold text on the left and a yellow arrow tile on the right (48px, or 40px in the side column). On hover the text is underlined and the tile goes pale.

### Hypothesis frame

The signature panel for a guess. The stripe runs at 135 degrees in 10px bands of Forecast Yellow and Pale Yellow. It shows as a 12px frame. The text sits on a white panel inside, never on the stripe. The panel always has the title "Hypothesis, not a measurement", a confidence sentence in bold, and a note that a model wrote it.

### Trend chart and front line

The signature chart. A thick blue line runs over thin gridlines. A front line with triangles stands between the baseline month and the focus month. It is red and points down for a fall. It is blue and points up for a rise. A label gives the word and the size, such as "Down 14.2%".

- The front appears only when there is a change.
- If the two months are not neighbours, the front becomes a bracket across the whole stretch.
- The baseline month is an open ring. The focus month is a filled dot.
- The caption says where the scale starts.
- The chart reads by pointer, touch and arrow keys. The same figures are in a table under it.

### Region rows

One row per region, at least 39px high, with a rule above. Each has the name, a 16px bar, a triangle with the amount, and the percentage. Bars share one scale, and the largest move fills the track. Bars show size. Colour and triangle show direction. A region that did not move has no bar, only the words "No change".

### Key

Two 20px bars, one solid and one striped, each with a bold line and a short explanation. It is shown on the empty and loading screens, before an answer arrives.

### Loading ruler

A 16px track from 0 to 90 seconds. Usual Blue marks the usual range and Bulletin Blue fills with real elapsed time. It does not claim a percentage done.

### Disclosure and SQL

An underlined link at weight 600 with an open chevron. The underline thickens on hover. SQL sits on white in Overpass Mono, and scrolls after 24rem. Quoted values never break across lines. A Copy SQL button stands beside a note on who wrote the query and whether it ran. The button reads "Copied" for two seconds and keeps its width.

### Tables

No box and no fill. Rows have a 1px rule above and 7px vertical padding. Column heads are bold. Row heads are regular. When the main column is 740px wide or less, the two figures go below their change, so a pair never splits.

### Notice

White with a 2px ink outline and 6px corners. Used when a service is down or a follow-up fails.

### Motion

The trend line draws once in 700ms with cubic-bezier(0.16, 1, 0.3, 1). Nothing else moves on its own. With reduced motion, the line is simply there.

## Do's and Don'ts

### Do:

- **Do** put the number first, then the change in words, then the chart.
- **Do** frame every hypothesis with the stripe and keep its text on white.
- **Do** pair each rise or fall colour with a triangle, and give screen readers the word.
- **Do** use #a80d24 for red text and #c8102e for red shapes.
- **Do** say where a chart scale starts, above all when it does not start at zero.
- **Do** keep every press target at least 44px high.
- **Do** use `tabular-nums` for all figures.
- **Do** keep the stripe, bars and key colours in forced-colours mode (`forced-color-adjust: none`).

### Don't:

- **Don't** use the stripe for anything but a hypothesis or its key.
- **Don't** use red for errors, warnings or delete actions.
- **Don't** use yellow for a measured figure or a rise.
- **Don't** use a solid triangle for menus, disclosure or play. It means a rise or a fall.
- **Don't** add shadows, blurs or soft gradients.
- **Don't** put sections in cards. White panels are for input, hypothesis, SQL and notices.
- **Don't** draw a front line when nothing changed.
- **Don't** show a fake progress percentage while waiting.
