import React from "react";
import { IconArrowRight } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import Image from "next/image";
import styled from "styled-components";
import type { TFunction } from "next-i18next/pages";
import { breakpoints } from "../modules/const";
import { Flex, H1 } from "../styled";
import { IconButton } from "./IconButton";

const IMAGE_WIDTH = "418";
const IMAGE_HEIGHT = "350";
const BREAKPOINT = breakpoints.m;

const STATUS_CODES_WITH_SECOND_PARAGRAPH = new Set([403]);
const STATUS_CODES_WITH_FRONTPAGE_LINK = new Set([403, 404, 500]);
const STATUS_CODES_WITH_NONGENERIC_CONTENT = new Set([403, 404, 500, 503]);

type ErrorContainerProps = Readonly<{
  statusCode?: number;
  title?: string;
  body?: string;
  imgSrc?: string;
  imgAlt?: string;
  feedbackUrl?: string | null;
  children?: React.ReactNode;
}>;

const ErrorWrapper = styled.div`
  display: flex;
  flex-direction: column;
  gap: var(--spacing-xl);
  padding-top: var(--spacing-xl);
  flex-grow: 1;
  @media (min-width: ${BREAKPOINT}) {
    flex-direction: row;
  }
`;

const StyledImage = styled(Image)`
  object-fit: contain;
  margin: 0 auto;
  width: 80%;
  max-width: ${`${IMAGE_WIDTH}px`};
  height: auto;
  @media (min-width: ${BREAKPOINT}) {
    flex-grow: 1;
    display: flex;
    max-width: ${`${IMAGE_WIDTH}px`};
    width: auto;
  }
  /* stylelint-disable-next-line property-no-vendor-prefix -- Safari doesn't support user-select */
  -webkit-user-select: none;
  user-select: none;
`;

const TextContent = styled.div`
  display: flex;
  flex-direction: column;
  gap: var(--spacing-l);
  justify-content: center;
  @media (min-width: ${BREAKPOINT}) {
    order: -1;
    flex-grow: 1;
    gap: var(--spacing-xl);
  }
`;

const Body = styled.p`
  margin: 0;
`;

function constructFeedbackUrl(i18n: { language: string }, feedbackUrl?: string | null) {
  if (!feedbackUrl) {
    return null;
  }
  try {
    const url = new URL(feedbackUrl);
    url.searchParams.set("lang", i18n.language);
    return url.toString();
  } catch {
    return null;
  }
}

function statusCodeText({
  statusCode,
  title,
  body,
  t,
}: Readonly<{
  statusCode?: number;
  title?: string;
  body?: string;
  t: TFunction;
}>) {
  const statusCodeString = STATUS_CODES_WITH_NONGENERIC_CONTENT.has(statusCode ?? 0)
    ? statusCode?.toString()
    : "generic";
  return (
    <>
      <H1 data-testid={`error__${statusCode}--title`}>
        {statusCode != null && statusCode !== 500 ? `${statusCode}: ` : ""}
        {title ?? t(`errors:${statusCodeString}.heading`)}
      </H1>
      <Body data-testid={`error__${statusCode}--body`}>{body ?? t(`errors:${statusCodeString}.body`)}</Body>
      {STATUS_CODES_WITH_SECOND_PARAGRAPH.has(statusCode ?? 0) && (
        <Body data-testid={`error__${statusCode}--body2`}>{t(`errors:${statusCodeString}.body2`)}</Body>
      )}
    </>
  );
}

export function ErrorContainer({
  statusCode,
  title,
  body,
  feedbackUrl,
  imgSrc,
  imgAlt,
  children,
}: ErrorContainerProps) {
  const { t, i18n } = useTranslation();

  return (
    <ErrorWrapper>
      <StyledImage
        loading="eager"
        src={
          imgSrc ??
          (STATUS_CODES_WITH_NONGENERIC_CONTENT.has(statusCode ?? 0)
            ? `/images/${statusCode}-error.png`
            : "/images/generic-error.png")
        }
        alt={(imgAlt ?? statusCode) ? t(`errors:${statusCode}.heading`) : t("errors:generic.heading")}
        width={IMAGE_WIDTH}
        height={IMAGE_HEIGHT}
        aria-hidden="true"
        onMouseDown={(evt) => evt.preventDefault()}
      />
      <TextContent>
        {children || statusCodeText({ statusCode, title, body, t })}
        <Flex $direction="column" $gap="xs">
          <IconButton
            label={t("errors:buttons.contact")}
            icon={<IconArrowRight />}
            href={constructFeedbackUrl(i18n, feedbackUrl) ?? feedbackUrl}
            rel="noopener noreferrer"
            data-testid="error__contact-button"
          />
          {STATUS_CODES_WITH_FRONTPAGE_LINK.has(statusCode ?? 0) && (
            <IconButton
              label={t("errors:buttons.backToHome")}
              icon={<IconArrowRight />}
              href="/"
              data-testid="error__frontpage-button"
            />
          )}
        </Flex>
      </TextContent>
    </ErrorWrapper>
  );
}
