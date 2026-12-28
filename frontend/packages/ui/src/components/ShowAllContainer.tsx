import React, { useState } from "react";
import type { HTMLAttributes } from "react";
import { IconAngleDown, IconAngleUp } from "hds-react";
import styled from "styled-components";
import { AutoGrid, Flex } from "../styled";
import { IconButton } from "./IconButton";

export type ShowAllContainerProps = Readonly<
  Omit<HTMLAttributes<HTMLDivElement>, "children"> & {
    showAllLabel: string;
    showLessLabel?: string;
    // How many children show when the container is closed.
    maximumNumber?: number;
    minWidth?: string;
    alignButton?: "left" | "right";
    renderAsUl?: boolean;
    initiallyOpen?: boolean;
    // Give isOpen and onIsOpenChange to control the open state from the parent.
    isOpen?: boolean;
    onIsOpenChange?: (isOpen: boolean) => void;
    // Content next to the toggle button, such as a checkbox filter.
    extraShowMoreContent?: React.ReactElement;
    children: React.ReactElement[] | React.ReactElement;
  }
>;

// A styled component, so that "as" can change the element.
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
