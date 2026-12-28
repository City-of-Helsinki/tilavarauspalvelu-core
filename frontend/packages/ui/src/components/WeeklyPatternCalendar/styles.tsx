import React from "react";
import styled, { css } from "styled-components";
import { unavailableBackgroundSVG } from "@ui/components/calendar/utils";
import { fontBold } from "@ui/styled";
import { gridTableStyles } from "../CalendarGrid/styles";
import type { CellAppearance } from "./types";

/** `invalid` is a run that getRunError rejects. Its legend swatch is split, so it also shows the priority by shape. */
export type LegendState = CellAppearance | "open" | "closed" | "unavailable" | "invalid";
export type LegendItem = { state: LegendState; label: string; current?: boolean };

export const arrow = css`
  content: "";
  position: absolute;
  z-index: 1;
  left: 8px;
  top: 3px;
  width: 0;
  height: 0;
  border-left: 5px solid transparent;
  border-right: 5px solid transparent;
`;

// The fill applies to every cell of a run. The arrow is separate, so that only the first cell shows it.
export const primaryFill = css`
  background: var(--color-bus);
  color: var(--color-white);
`;

export const secondaryFill = css`
  background: var(--color-engel);
  color: var(--color-black);
`;

// Primary and secondary differ by shape as well as colour, so they stay distinguishable without colour.
export const primaryIndicator = css`
  &::after {
    ${arrow};
    border-bottom: 8px solid var(--color-white);
  }
`;

export const secondaryIndicator = css`
  &::after {
    ${arrow};
    border-top: 8px solid var(--color-black);
  }
`;

// Fill and arrow together, for the legend swatch where the arrow always shows.
const primaryFragment = css`
  ${primaryFill};
  ${primaryIndicator};
`;

const secondaryFragment = css`
  ${secondaryFill};
  ${secondaryIndicator};
`;

// The cell stays in the table's flow (the shared styles make it `position: relative`, the box `::before` fills).
// An absolute cell would leave its row, and the cells after it would slide one column to the left.
const eventBackground = (appearance: CellAppearance) => css`
  background: transparent;
  padding-right: var(--spacing-3-xs);
  &::before {
    display: block;
    content: "";
    position: absolute;
    z-index: 1;
    inset: 0 var(--event-gap) -2px; /* Draw over the bottom border of the cell. */
    padding-inline: var(--spacing-3-xs);
    ${appearance === "secondary" && "border-inline: 1px solid var(--border-color)"};
    font-size: var(--fontsize-body-s);
    text-align: right;
    color: ${appearance === "primary" ? "var(--color-white)" : "var(--color-black)"};
    background-color: ${appearance === "primary" ? "var(--color-bus)" : "var(--color-engel)"};
  }

  &[data-run-start] {
    z-index: 2;

    /* The time label of the run, on top of the ::before box. */
    & > [data-run-time] {
      position: absolute;
      z-index: 2;
      inset: 0 var(--event-gap) auto;
      padding-top: var(--spacing-4-xs);
      padding-inline: var(--spacing-3-xs);
      ${appearance === "secondary" && "border-inline: 1px solid transparent"};
      font-size: var(--fontsize-body-s);
      text-align: right;
      color: ${appearance === "primary" ? "var(--color-white)" : "var(--color-black)"};
      pointer-events: none;
    }
    &[data-run-end] {
      & > [data-run-time] {
        padding-top: 0;
        translate: 0 -1px; /* Make the time text fit inside the box */
      }
      &::after {
        top: 1px;
      }
    }
  }

  /*
    Only the ends of a block are rounded. Touching runs of different data join square and without a gap.
    The earlier box reaches over the cell border (the -2px above) and the later box covers its own top border.
  */
  &[data-block-start]::before {
    border-top-left-radius: var(--event-border-radius);
    border-top-right-radius: var(--event-border-radius);
  }

  &[data-run-start]:not([data-block-start])::before {
    top: -1px;
  }

  &[data-block-end]::before {
    bottom: 0;
    border-bottom-left-radius: var(--event-border-radius);
    border-bottom-right-radius: var(--event-border-radius);
  }
`;

/**
 * The grid's own box. A view that needs another size, or another colour, sets one of these custom properties on
 * an ancestor, or through the calendar's `style` prop:
 *
 * - `--weekly-pattern-height`, the height of the box. `auto` drops the inner vertical scroll and lets the page
 *   carry the whole grid.
 * - `--weekly-pattern-day-min-width`, how narrow a weekday column may get before the box scrolls sideways.
 * - `--weekly-pattern-step-height`, the height of one row.
 * - `--weekly-pattern-width`, the width of the table. `0` shrinks it to the day column minimums instead of filling the box.
 * - `--weekly-pattern-selection-color`, the colour of the frame around the Selection in select mode.
 *
 * The defaults suit the application funnel and the staff application view, which pass nothing.
 */
export const WeeklyPatternRoot = styled.div`
  --border-color: var(--color-black-50);
  --selection-color: var(--weekly-pattern-selection-color, var(--color-black-80));
  ${gridTableStyles};

  position: relative;

  /*
    The root is not a scroll container itself (the scroller inside it is), so as a grid or flex item it would grow to
    the table's min-width and widen the whole page on phones. min-width: 0 lets it shrink and the scroller scroll.
  */
  min-width: 0;

  /*
    The shared table has fixed layout and a colgroup, so all weekday columns have the same width.
    The min-width stops the columns from getting too thin. The scroller scrolls instead.
  */
  table {
    /* Fills the box by default. A view that sets --weekly-pattern-width to 0 gets a table just as wide as its minimum. */
    width: var(--weekly-pattern-width, 100%);
    min-width: calc(var(--time-column-width) + 7 * var(--weekly-pattern-day-min-width, 110px));
    user-select: none;
    -webkit-touch-callout: none; /* No iOS callout on the long press that starts touch painting. */
    /* stylelint-disable-next-line plugin/no-unsupported-browser-features -- iOS Safari has manipulation. Desktop Safari has no touch. */
    touch-action: manipulation;

    /* The shared table styles read --step-height, so the override arrives through it. */
    --step-height: var(--weekly-pattern-step-height, 12px);
    --time-column-width: 30px; /* Just wide enough for a time label like "14". The other columns split the rest evenly. */
    --event-gap: var(--spacing-3-xs);
    --event-border-radius: 4px;
  }

  thead th,
  thead td {
    font-size: var(--fontsize-body-m);
    border-bottom: 1px solid var(--border-color);
    z-index: 3;
  }

  /* The empty corner above the time labels sticks to both edges, so the weekday headers slide under it. */
  thead td {
    left: 0;
    z-index: 4;
    border: none;
    padding: 0;
  }

  tbody th {
    ${fontBold};
    font-size: var(--fontsize-body-m);
    text-align: center;
    vertical-align: top;
    white-space: nowrap;
    z-index: 3;
    border-top: 1px solid var(--color-black-20);
  }

  tbody td {
    padding: 0 var(--spacing-2-xs) 0 0;
    width: calc((100% - var(--time-column-width)) / 7);
    cursor: pointer;
    text-align: center;
    font-size: 12px;
    line-height: 0.9;
    color: transparent;
    transition:
      color 0.1s ease-in-out,
      background 0.1s ease-in-out,
      box-shadow 0.1s ease-in-out;
    border-top: 1px solid var(--color-black-10);

    &[data-hour-start] {
      border-top: 1px solid var(--border-color);
    }

    &[data-appearance="primary"] {
      ${eventBackground("primary")};
    }

    &[data-appearance="secondary"] {
      ${eventBackground("secondary")};
      border-inline: 1px solid var(--border-color);

      /* The outline closes only at the block's ends. Next to a primary run, the change of colour shows the seam. */
      &[data-block-start]::before {
        box-shadow: inset 0 1px 0 var(--color-black-50);
      }

      &[data-block-end]::before {
        box-shadow: inset 0 -1px 0 var(--color-black-50);
      }

      &[data-block-start][data-block-end]::before {
        box-shadow:
          inset 0 1px 0 var(--color-black-50),
          inset 0 -1px 0 var(--color-black-50);
      }
    }

    &[aria-disabled="true"] {
      cursor: default;
    }

    &[data-availability="closed"] {
      /* A run can be on closed cells when at least one space can be reserved at that time. The hatch pattern shows through it. */
      &[data-appearance="primary"],
      &[data-appearance="secondary"] {
        cursor: pointer;
        background-image: ${unavailableBackgroundSVG};
        background-size: auto calc(var(--step-height) / 2);
      }

      /* A darker colour with lower opacity. It also marks the parts of the run that are on closed cells. */
      &[data-appearance="primary"]::before {
        background-color: var(--color-bus-dark-alpha-60);
      }

      &[data-appearance="secondary"]::before {
        background-color: var(--color-engel-dark-alpha-75);
      }
    }

    /* None of the reservation units can be booked here, so nothing can be painted either. */
    &[data-availability="unavailable"] {
      border-top-color: var(--color-black-alpha-10);
      background: var(--color-black-30);
      &[data-hour-start] {
        border-top-color: var(--color-black-alpha-50);
      }
    }

    /* The arrow only marks where a run begins, not every cell in it. */
    &[data-appearance="primary"][data-run-start] {
      ${primaryIndicator};
    }

    &[data-appearance="secondary"][data-run-start] {
      ${secondaryIndicator};
    }

    /*
      A run that getRunError rejects. The arrow stays, so the run still shows its priority by shape.
      The selectors repeat [data-appearance] and [data-run-start] to outweigh the appearance, closed and arrow rules.
    */
    &[data-invalid][data-appearance]::before {
      background-color: var(--color-error);
      border-color: var(--color-error);
      box-shadow: none;
    }
    &[data-invalid][data-appearance][data-run-start] {
      /* The arrow is a border triangle: primary draws the bottom border, secondary the top. Only the drawn one shows. */
      &::after {
        border-top-color: var(--color-white);
        border-bottom-color: var(--color-white);
      }
      & > [data-run-time] {
        color: var(--color-white);
      }
    }

    /*
      An invalid secondary run is light, so it also differs from an invalid primary run by colour.
      It comes after the rules above, so it wins at equal specificity.
    */
    &[data-invalid][data-appearance="secondary"] {
      &::before {
        background-color: var(--color-error-light);
        border-color: var(--color-error);
      }
      &[data-block-start]::before {
        box-shadow: inset 0 1px 0 var(--color-error);
      }
      &[data-block-end]::before {
        box-shadow: inset 0 -1px 0 var(--color-error);
      }
      &[data-block-start][data-block-end]::before {
        box-shadow:
          inset 0 1px 0 var(--color-error),
          inset 0 -1px 0 var(--color-error);
      }
      &[data-run-start] {
        &::after {
          border-top-color: var(--color-black);
        }
        & > [data-run-time] {
          color: var(--color-black);
        }
      }
    }
  }

  /*
    Select mode draws one frame around the Selection. The frame is a box shadow, so it takes no space and the focus
    outline shows on top of it. The top and bottom edges turn on by colour, not by offset, because a unitless zero
    offset is not a length and drops the whole box shadow.
  */
  table[data-select] tbody td[data-selected] {
    --selection-top-color: transparent;
    --selection-bottom-color: transparent;

    box-shadow:
      inset 3px 0 0 0 var(--selection-color),
      inset -3px 0 0 0 var(--selection-color),
      inset 0 3px 0 0 var(--selection-top-color),
      inset 0 -3px 0 0 var(--selection-bottom-color);

    &[data-selection-start] {
      --selection-top-color: var(--selection-color);
    }

    &[data-selection-end] {
      --selection-bottom-color: var(--selection-color);
    }
  }

  [data-readonly] td,
  [data-disabled] td {
    cursor: default;
  }

  tr:last-child td {
    border-bottom: 1px solid var(--border-color);
  }

  table:not([aria-readonly]) tbody td[data-availability="open"]:not([data-appearance]):hover {
    color: var(--color-black-30);
    background: var(--color-black-5);
  }
`;

/*
  overflow-x makes the grid scroller a scroll container in both directions, so a sticky <thead> inside it cannot
  stick to the page. This visual copy of the header is outside the scroller. The real <thead> stays for assistive technology.
*/
export const WeeklyPatternStickyHeader = styled.div`
  position: sticky;
  top: 0;
  z-index: 5;
  overflow: hidden;
`;

export const WeeklyPatternScroller = styled.div`
  overflow-x: auto;
  height: var(--weekly-pattern-height, auto);

  /* The visible header is the sticky copy. This one stays for screen readers but takes no space. */
  && thead th,
  && thead td {
    height: 0;
    padding: 0;
    border: 0;
  }
`;

/* Placed by RunErrorTooltip with a transform, so it starts at the window's top-left corner. */
export const WeeklyPatternTooltip = styled.div`
  position: fixed;
  top: 0;
  left: 0;
  z-index: var(--tilavaraus-stack-popup-menu);
  max-width: min(260px, calc(100vw - 12px));
  padding: var(--spacing-2-xs) var(--spacing-xs);
  border-radius: 4px;
  background: var(--color-black-90);
  color: var(--color-white);
  font-size: var(--fontsize-body-s);
  line-height: var(--lineheight-m);
  box-shadow: 0 2px 6px rgb(0 0 0 / 0.25);
`;

/* The legend has to wrap. Long labels on one line set the page's minimum width, which zooms out the page on phones. */
const LegendList = styled.ul`
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-xs);
  margin: 0;
  padding: 0;
  list-style: none;
`;

const LegendItemRow = styled.li`
  display: flex;
  align-items: center;
  gap: var(--spacing-2-xs);
  &[aria-current="true"] {
    font-family: var(--font-bold), sans-serif;
  }
`;

const LegendBox = styled.div<{ $state: LegendState }>`
  position: relative;
  flex: none; /* Keep the swatch square when the label next to it wraps. */
  box-sizing: border-box;
  width: 30px;
  height: 30px;
  border: 1px solid var(--color-black-50);

  --primary-error: var(--color-error);
  --secondary-error: var(--color-error-light);
  background-color: ${({ $state }) =>
    $state === "unavailable"
      ? "var(--color-black-30)"
      : $state === "closed"
        ? "var(--color-black-5)"
        : "var(--color-white)"};
  ${({ $state }) => ($state === "primary" ? primaryFragment : $state === "secondary" ? secondaryFragment : "")}
  ${({ $state }) => $state === "closed" && `background-color: var(--color-black-10); background-image: ${unavailableBackgroundSVG}; background-size: auto 10px; background-repeat: repeat;`}
  ${({ $state }) =>
    $state === "invalid" &&
    `width: 45px;
    background: linear-gradient(105deg, rgb(from var(--color-error) r g b / .7) 0 50%, rgb(from var(--color-error) r g b / .3) 50% 100%);
    &:before {
      content: "";
      position: absolute;
      z-index: 1;
      left: 4px;
      top: 3px;
      width: 0;
      height: 0;
      border-left: 5px solid transparent;
      border-right: 5px solid transparent;
      border-top: 8px solid var(--color-white);
    }
    &:after {
      content: "";
      position: absolute;
      z-index: 1;
      left: auto;
      right: 4px;
      top: 3px;
      width: 0;
      height: 0;
      border-left: 5px solid transparent;
      border-right: 5px solid transparent;
      border-bottom: 8px solid var(--color-black);
      border-top: none;
    }`}
  [aria-current="true"] > & {
    box-shadow: 0 0 0 2px var(--color-focus-outline);
  }
`;

export function WeeklyPatternLegend({
  items: itemList,
}: Readonly<{ items: ReadonlyArray<LegendItem> }>): React.ReactElement {
  return (
    <LegendList data-testid="weekly-pattern__legend">
      {itemList.map(({ state, label, current }) => (
        <LegendItemRow key={state} aria-current={current ? "true" : undefined}>
          <LegendBox $state={state} aria-hidden="true" />
          <span>{label}</span>
        </LegendItemRow>
      ))}
    </LegendList>
  );
}
