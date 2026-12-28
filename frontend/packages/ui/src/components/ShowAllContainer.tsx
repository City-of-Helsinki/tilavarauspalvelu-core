import React, { useState } from "react";
import type { HTMLAttributes } from "react";
import { IconAngleDown, IconAngleUp } from "hds-react";
import styled from "styled-components";
import { AutoGrid, Flex } from "../styled";
import { IconButton } from "./IconButton";

export type ShowAllContainerProps = Readonly<
  Omit<HTMLAttributes<HTMLDivElement>, "children"> & {
    // Label-text for the "show all" toggle-button
    showAllLabel: string;
    // Label-text for the "show less" toggle-button (optional, defaults to showAllLabel)
    showLessLabel?: string;
    // Maximum number of child elements shown unless "Show all" is toggled
    maximumNumber?: number;
    minWidth?: string;
    // "Show all"-button alignment <"left" | "right> (optional, defaults to "right")
    alignButton?: "left" | "right";
    // Should the component return an <ul> element (optional, defaults to false)
    renderAsUl?: boolean;
    // Should the component be open on initial render
    initiallyOpen?: boolean;
    // Give isOpen and onIsOpenChange to control the open state from the parent
    isOpen?: boolean;
    onIsOpenChange?: (isOpen: boolean) => void;
    // Extra content to show next to the "Show all" button, e.g. checkbox filter
    extraShowMoreContent?: React.ReactElement;
    // All the elements to show, when "show all" is toggled
    children: React.ReactElement[] | React.ReactElement;
  }
>;

// styled component so we can use "as" to cast the html element
const Div = styled.div``;

export function ShowAllContainer({
  showAllLabel,
  showLessLabel = showAllLabel,
  maximumNumber = 0,
  minWidth = "18rem",
  alignButton = "left",
  renderAsUl = false,
  initiallyOpen = false,
  isOpen,
  onIsOpenChange,
  extraShowMoreContent,
  children,
  ...rest
}: ShowAllContainerProps) {
  // Use initiallyOpen only when the component is rendered for the first time
  const [showAllState, setShowAllState] = useState<boolean>(initiallyOpen);
  const showAll = isOpen ?? showAllState;
  const handleToggle = () => {
    setShowAllState(!showAll);
    onIsOpenChange?.(!showAll);
  };

  const count = Array.isArray(children) ? children.length : 1;
  const content = showAll ? children : Array.isArray(children) ? children.slice(0, maximumNumber) : null;

  return (
    <Flex {...rest}>
      {count > 1 ? (
        <AutoGrid
          $minWidth={minWidth}
          as={renderAsUl ? "ul" : "div"}
          data-testid="show-all__content"
          className="ShowAllContainer__Content"
          aria-live="polite"
          aria-expanded={showAll}
        >
          {content}
        </AutoGrid>
      ) : (
        <Div
          as={renderAsUl ? "ul" : "div"}
          data-testid="show-all__content"
          className="ShowAllContainer__Content"
          aria-live="polite"
          aria-expanded={showAll}
        >
          {content}
        </Div>
      )}
      {count > maximumNumber && (
        <Flex
          $alignItems="center"
          $direction={`row${alignButton === "right" ? "-reverse" : ""}`}
          $justifyContent="space-between"
        >
          <IconButton
            label={showAll ? showLessLabel : showAllLabel}
            icon={showAll ? <IconAngleUp /> : <IconAngleDown />}
            onClick={handleToggle}
            className="ShowAllContainer__ToggleButton"
            data-testid="show-all__toggle-button"
          />
          {extraShowMoreContent}
        </Flex>
      )}
    </Flex>
  );
}
