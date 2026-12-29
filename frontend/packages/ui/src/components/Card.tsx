import React from "react";
import type { ElementType } from "react";
import Link from "next/link";
import styled from "styled-components";
import { breakpoints } from "../modules/const";
import { Flex, fontMedium } from "../styled";

type CardVariant = "default" | "vertical";

export type CardInfoItem = {
  /** A fixed name for the item, such as "price". Two items can have the same value, so the value is not a safe key. */
  key: string;
  value: string;
  icon?: React.ReactElement;
  testId?: string;
};

export type CardProps = Readonly<{
  heading: string;
  headingTestId?: string;
  headingLevel?: 1 | 2 | 3 | 4 | 5 | 6;
  text?: string;
  textTestId?: string;
  variant?: CardVariant;
  backgroundColor?: string;
  testId?: string;
  link?: string;
  imageSrc?: string;
  imageAlt?: string;
  tags?: React.ReactElement[];
  infos?: CardInfoItem[];
  buttons?: React.ReactElement[];
  children?: React.ReactNode;
  className?: string;
  style?: React.CSSProperties;
  LinkComponent?: LinkComponent;
}>;

const Wrapper = styled.div<{ $bgColor: string }>`
  &,
  * {
    box-sizing: border-box;
  }
  background-color: ${(props) => props.$bgColor};
  display: flex;
  height: 100%;
  width: 100%;
  flex-direction: column;
  align-items: stretch;

  &.card--with-link {
    img {
      cursor: pointer;
    }
    .card__image:hover ~ * .card__header {
      text-decoration: underline;
    }
  }
  @media (min-width: ${breakpoints.m}) {
    &.card--default {
      flex-direction: row;
    }
  }
`;

const ImageWrapper = styled(Flex).attrs({
  $gap: "none",
  $alignItems: "center",
  $justifyContent: "center",
  $direction: "row",
})`
  overflow: hidden;
  width: 100%;
  max-height: 220px;
  background: var(--color-black-20);
  a {
    display: block;
    width: 100%;
    height: 100%;
  }
  @media (min-width: ${breakpoints.m}) {
    .card--default & {
      max-width: 200px;
      max-height: unset;
    }
  }

  @media (min-width: ${breakpoints.l}) {
    width: 100%;
    max-height: 205px;
    .card--default & {
      max-width: 190px;
    }
  }
`;

const Image = styled.img`
  display: block;
  object-fit: cover;
  object-position: center;
  width: 100%;
  height: 100%;
  max-height: 146px;
  @media (max-width: ${breakpoints.m}) {
    min-height: 220px;
    max-height: 220px;
  }
`;

const CardContent = styled.div<{ $itemCount: number }>`
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: var(--spacing-s);
  position: relative;
  width: 100%;
  padding: var(--spacing-s) var(--spacing-m);
  flex-grow: 1;
  font-size: var(--fontsize-body-m);

  @media (min-width: ${breakpoints.m}) {
    .card--default & {
      display: grid;
      grid-template-rows: repeat(2, auto);
      grid-template-columns: repeat(2, auto);
      gap: 0;
      padding: var(--spacing-m);
    }
    .card--default.card--with-image.card--with-tags & {
      margin-top: 0;
    }
  }

  @media (min-width: ${breakpoints.l}) {
    .card--default & {
      gap: 0;
    }
  }
`;

const ChildContainer = styled.div`
  grid-column: 1;
  grid-row: 2;
  align-content: end;
`;

// Own copies of the react-router-dom types, so that this package does not depend on it.
type LinkProps = {
  children: React.ReactNode;
  tabIndex?: number;
  "aria-hidden"?: boolean;
  to: To;
};
type LinkComponent = React.ForwardRefExoticComponent<LinkProps & React.RefAttributes<HTMLAnchorElement>>;
type To = string | Partial<Path>;
type Path = {
  pathname: string;
  search: string;
  hash: string;
};

function WrapWithLink({
  content,
  link,
  isFocusable = true,
  LinkComponent,
}: Readonly<{
  content: React.ReactElement;
  link?: string;
  isFocusable?: boolean;
  LinkComponent?: LinkComponent;
}>): React.ReactElement {
  if (!link) {
    return content;
  }
  // The image link goes to the same page as the heading link, so it stays out of the tab order and the accessibility tree.
  const tabIndex = isFocusable ? undefined : -1;
  const isHidden = isFocusable ? undefined : true;
  if (LinkComponent) {
    return (
      <LinkComponent tabIndex={tabIndex} aria-hidden={isHidden} to={link}>
        {content}
      </LinkComponent>
    );
  }
  return (
    <Link tabIndex={tabIndex} aria-hidden={isHidden} href={link}>
      {content}
    </Link>
  );
}

/** A card with a heading and text. It can also show an image, tags, infos and buttons. Children come after the text. */
export function Card({
  heading,
  headingTestId,
  headingLevel = 3,
  text = "",
  textTestId,
  variant = "default",
  backgroundColor = "var(--color-black-5)",
  testId,
  link,
  imageSrc,
  imageAlt = "",
  tags: tagList,
  infos: infoList,
  buttons: buttonList,
  children,
  className,
  style,
  LinkComponent,
}: CardProps): React.ReactElement {
  const wrapperClassList = [`card--${variant ?? "default"}`];
  let itemCount = 1; // Texts are always present
  if (imageSrc) wrapperClassList.push("card--with-image");
  if (link) wrapperClassList.push("card--with-link");
  if (tagList) {
    wrapperClassList.push("card--with-tags");
    itemCount++;
  }
  if (infoList) itemCount++;
  if (buttonList) itemCount++;

  return (
    <Wrapper
      $bgColor={backgroundColor}
      className={`${className} ${wrapperClassList.join(" ")}`}
      style={style}
      data-testid={testId}
    >
      {imageSrc && (
        <ImageWrapper className="card__image">
          <WrapWithLink
            content={<Image src={imageSrc} alt={imageAlt} aria-hidden="true" />}
            link={link}
            isFocusable={false}
            LinkComponent={LinkComponent}
          />
        </ImageWrapper>
      )}
      <CardContent $itemCount={itemCount}>
        <Texts
          heading={heading}
          headingTestId={headingTestId}
          headingLevel={headingLevel}
          text={text}
          textTestId={textTestId}
          link={link}
          LinkComponent={LinkComponent}
        />
        {children && <ChildContainer>{children}</ChildContainer>}
        {infoList && <Infos infos={infoList} />}
        {tagList && <Tags tags={tagList} />}
        {buttonList && <Buttons buttons={buttonList} />}
      </CardContent>
    </Wrapper>
  );
}

// The mobile styles of all containers are almost the same as the vertical card.
// So only the default variant needs desktop styles.
const TextContainer = styled.div`
  grid-column: 1;
  grid-row: 1;
  gap: var(--spacing-s);
  a {
    text-decoration-color: var(--color-black);
    &:not(:hover) {
      text-decoration: none;
    }
  }

  @media (min-width: ${breakpoints.m}) {
    .card--default & {
      grid-column: 1;
      grid-row: 1;
    }
  }
`;

const TagContainer = styled.div`
  display: flex;
  gap: var(--spacing-xs);
  grid-column: 1;
  grid-row: 1;
  order: -1;
  justify-content: flex-start;

  /* display the tags on top of the image */
  .card--with-image & {
    position: absolute;
    top: calc(0px - var(--spacing-layout-m));
  }

  @media (min-width: ${breakpoints.m}) {
    .card--default & {
      position: relative;
      top: 0;
      grid-column: 2;
      align-items: flex-start;
      justify-content: flex-end;
      margin-top: 0;
    }
  }
`;

const InfoContainer = styled.div`
  display: flex;
  flex-direction: column;
  grid-row: 2;
  gap: var(--spacing-3-xs);
  margin-right: auto;
  justify-content: space-evenly;
  font-size: var(--fontsize-body-s);

  @media (min-width: ${breakpoints.m}) {
    .card--default & {
      grid-row: 2;
    }
  }

  @media (min-width: ${breakpoints.l}) {
    .card--default & {
      grid-row: 2;
      flex-direction: row;
      gap: var(--spacing-l);
    }
  }
`;

const ButtonContainer = styled.div`
  display: flex;
  grid-row: 3;
  width: 100%;
  gap: var(--spacing-xs);
  flex-direction: column;
  align-items: flex-end;
  > * {
    width: 100%;
  }

  @media (min-width: ${breakpoints.m}) {
    .card--default & {
      max-width: 100%;
      grid-column: 2;
      grid-row: 2;
      flex-direction: row;
      justify-content: flex-end;
      gap: var(--spacing-s);
      > * {
        width: auto;
      }
    }
  }
`;

const Text = styled.p`
  font-size: var(--fontsize-body-m);
  margin: 0;
`;

const Header = styled.h3`
  ${fontMedium};
  font-size: var(--fontsize-heading-s);
  margin: 0;
  .card--with-link a & {
    text-decoration: none;
    color: var(--color-black);
  }
`;

function Texts({
  heading,
  headingTestId,
  headingLevel,
  text,
  textTestId,
  link,
  LinkComponent,
}: Readonly<{
  heading: string;
  headingTestId?: string;
  headingLevel: 1 | 2 | 3 | 4 | 5 | 6;
  text: string;
  textTestId?: string;
  link?: string;
  LinkComponent?: LinkComponent;
}>) {
  const headingElement: ElementType = `h${headingLevel}`;
  return (
    <TextContainer>
      <WrapWithLink
        content={
          <Header className="card__header" as={headingElement} data-testid={headingTestId ?? "card__heading"}>
            {heading}
          </Header>
        }
        link={link}
        LinkComponent={LinkComponent}
      />
      <Text data-testid={textTestId ?? "card__content"}>{text}</Text>
    </TextContainer>
  );
}

function Tags({ tags: tagList }: Readonly<{ tags?: React.ReactElement[] }>) {
  if (!tagList) return null;
  return <TagContainer data-testid="card__tags">{tagList}</TagContainer>;
}

const InfoItem = styled(Flex).attrs({
  $gap: "2-xs",
  $alignItems: "center",
  $direction: "row",
})`
  font-size: var(--fontsize-body-s);
  margin-top: auto;
  p {
    margin: 0;
    font-size: var(--fontsize-body-s);
  }
`;

function Infos({ infos: infoList }: Readonly<{ infos?: CardInfoItem[] }>) {
  if (!infoList) return null;
  return (
    <InfoContainer>
      {infoList.map((info) => (
        <Info key={info.key} value={info.value} icon={info.icon} data-testid={info.testId} />
      ))}
    </InfoContainer>
  );
}

function Info({ value, icon, ...rest }: Readonly<{ value: string; icon?: React.ReactElement }>) {
  return (
    <InfoItem {...rest}>
      {icon}
      <p>{value}</p>
    </InfoItem>
  );
}

function Buttons({ buttons: buttonList }: Readonly<{ buttons?: React.ReactElement[] }>) {
  if (!buttonList) return null;
  return <ButtonContainer>{buttonList}</ButtonContainer>;
}
