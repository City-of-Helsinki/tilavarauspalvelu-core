import React from "react";
import { useMedia } from "react-use";
import { IconAngleLeft, IconAngleRight, IconSize } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import Link from "next/link";
import styled, { css } from "styled-components";
import { breakpoints } from "ui/src/modules/const";
import { Flex, fontMedium, truncatedText } from "ui/src/styled";

export type RouteItem = {
  title: string;
  slug?: string;
};

type BreadcrumbProps = Readonly<{
  routes: Readonly<RouteItem[]>;
}>;

const Nav = styled.nav<{ $isMobile?: boolean }>`
  display: flex;
  align-items: center;
  line-height: var(--spacing-3-xl);

  && > a {
    text-decoration: underline;
  }

  svg {
    margin: 0 var(--spacing-3-xs);
  }
`;

const Item = styled(Flex).attrs({
  $alignItems: "center",
  $direction: "row",
  $gap: "none",
})``;

const currentCss = css`
  color: var(--color-black);
  ${fontMedium}
`;

const LIMIT_DEFAULT_CH = 25;
const Anchor = styled(Link)<{ $isCurrent?: boolean; $isMobile?: boolean }>`
  && {
    display: inline-block;
    max-width: ${LIMIT_DEFAULT_CH}ch;
    ${truncatedText}
    ${({ $isCurrent }) => {
      if ($isCurrent) {
        return currentCss;
      }
      return `
            color: var(--color-black);
            text-decoration: underline;
          `;
    }}
  }
`;

const Slug = styled.span<{ $isCurrent?: boolean }>`
  ${({ $isCurrent }) => $isCurrent && currentCss}
  ${truncatedText}
  max-width: ${LIMIT_DEFAULT_CH}ch;
`;

function BreadcrumbImpl({
  routes: routeList,
  isMobile,
}: Readonly<Pick<BreadcrumbProps, "routes"> & { isMobile: boolean }>): React.ReactElement | null {
  const routesWithSlug = routeList?.filter((n) => n.slug != null && n.slug !== "");
  const lastRoute = routeList[routeList.length - 1];
  const lastRouteWithSlug = routesWithSlug[routesWithSlug.length - 1];
  const isMobileEnabled =
    isMobile && routesWithSlug.length > 0 && lastRoute != null && lastRoute.slug !== lastRouteWithSlug?.slug;

  if (!isMobileEnabled && isMobile) {
    return null;
  }

  if (isMobile) {
    return (
      <Item>
        <IconAngleLeft size={IconSize.Small} aria-hidden="true" />
        <Anchor href={lastRouteWithSlug?.slug ?? ""} $isMobile>
          {lastRouteWithSlug?.title ?? "-"}
        </Anchor>
      </Item>
    );
  }

  return (
    <>
      {routeList.map((item, index) => (
        <Item key={`${item.title}${item.slug}`}>
          {index > 0 && <IconAngleRight size={IconSize.Small} aria-hidden="true" />}
          {item.slug ? (
            <Anchor
              href={item.slug}
              $isCurrent={index === routeList.length - 1}
              aria-current={index === routeList.length - 1}
            >
              {item.title}
            </Anchor>
          ) : (
            <Slug $isCurrent={index === routeList.length - 1} aria-current={index === routeList.length - 1}>
              {item.title}
            </Slug>
          )}
        </Item>
      ))}
    </>
  );
}

export function Breadcrumb({ routes: routeList }: BreadcrumbProps): React.ReactElement {
  const { t } = useTranslation();
  const isMobile = useMedia(`(max-width: ${breakpoints.m})`, false);

  const routesWithFrontPage = [{ title: t("breadcrumb:frontpage"), slug: "/" }, ...routeList];
  return (
    <Nav data-testid="breadcrumb__wrapper" $isMobile={isMobile} aria-label={t("breadcrumb:breadcrumb")}>
      <BreadcrumbImpl routes={routesWithFrontPage} isMobile={isMobile} />
    </Nav>
  );
}
