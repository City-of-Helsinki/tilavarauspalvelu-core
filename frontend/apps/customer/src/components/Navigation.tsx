import React from "react";
import { useLocation } from "react-use";
import { Header, IconKey, IconLinkExternal, IconSignout, IconUser, LogoSize, TitleStyleType } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useRouter } from "next/router";
import styled from "styled-components";
import type { LanguageOption } from "hds-react";
import { Logo } from "ui/src/components/Logo";
import { signIn, signOut } from "ui/src/modules/browserHelpers";
import { breakpoints } from "ui/src/modules/const";
import { getLocalizationLang } from "ui/src/modules/helpers";
import { fontBold, fontMedium } from "ui/src/styled";
import type { CurrentUserFieldsFragment } from "@gql/gql-types";
import { env } from "@/env.mjs";
import { useSession } from "@/hooks";
import {
  applicationsPrefix,
  reservationsPrefix,
  reservationUnitPrefix,
  seasonalPrefix,
  singleSearchPrefix,
} from "@/modules/urls";

type NavigationProps = Readonly<{
  profileLink: string;
}>;

const Wrapper = styled.div`
  z-index: var(--tilavaraus-stack-order-navigation);
  @media (min-width: ${breakpoints.l}) {
    [class*="module_headerNavigationMenuContainer__"] li {
      a {
        margin: 0;
        &:focus {
          text-decoration: underline;
        }
      }

      span.active-wrapper {
        /* using box-shadow for a bottom border inside of the element, without affecting text positioning */
        box-shadow: 0 -4px 0 0 var(--color-black) inset;
        ${fontMedium}
      }
    }
  }

  #user-menu-dropdown {
    ul {
      display: flex;
      flex-direction: column;

      > * {
        display: flex;
        background: transparent;
        border: 0;
        justify-content: space-between;
        border-bottom: 1px solid var(--color-black-20);
        transition: background 0.2s;
        color: black;
        &:hover {
          background: var(--color-black-10);
          cursor: pointer;
          text-decoration: underline;
        }
      }
    }
    @media (max-width: ${breakpoints.l}) {
      font-size: var(--fontsize-body-l);
      ul > * {
        padding: var(--spacing-s);
      }
    }
  }

  #user-menu {
    button span svg {
      margin-top: 10px;
    }
    @media (max-width: ${breakpoints.l}) {
      [class*="HeaderActionBarItemButton-module_actionBarItemButton__"] {
        padding: var(--spacing-s);
      }
      &.visible [class*="HeaderActionBarItemButton-module_actionBarItemButton__"] {
        border-bottom: 1px solid var(--color-black-20) !important;
      }
      [class*="HeaderActionBarItemButton-module_actionBarItemButtonLabel__"] {
        font-size: var(--fontsize-body-l);
      }
    }
  }

  #hds-mobile-menu {
    ul > li {
      > span {
        li,
        a {
          display: block;
          width: 100%;
          font-size: var(--fontsize-body-xl);
        }
      }
      &:first-child {
        display: none;
      }
      a.active {
        ${fontBold}
      }
      &:hover,
      &:focus-within {
        background: var(--color-black-10);
        cursor: pointer;
        text-decoration: none;
      }
      a:hover {
        text-decoration: none;
      }
    }
  }

  [class*="HeaderActionBar-module_title__"] {
    @media (max-width: ${breakpoints.l}) {
      font-size: var(--fontsize-heading-s) !important;
      ${fontMedium}
    }
  }
`;

const menuItemList = [
  {
    label: "navigation:Item.home",
    routes: ["/"],
    exact: true,
  },
  {
    label: "navigation:Item.reservationUnitSearch",
    routes: [singleSearchPrefix, reservationUnitPrefix],
  },
  {
    label: "navigation:Item.spaceReservation",
    routes: [seasonalPrefix],
  },
  {
    label: "navigation:Item.reservations",
    routes: [reservationsPrefix],
    requireLogin: true,
  },
  {
    label: "navigation:Item.applications",
    routes: [applicationsPrefix],
    requireLogin: true,
  },
];

function constructName(firstName?: string, lastName?: string) {
  if (firstName && lastName) {
    return `${firstName} ${lastName}`;
  }
  if (firstName) {
    return firstName;
  }
  if (lastName) {
    return lastName;
  }
  return "";
}

function constructInitials(firstName?: string, lastName?: string) {
  if (firstName && lastName) {
    return `${firstName.charAt(0).toUpperCase()} ${lastName.charAt(0).toUpperCase()}`;
  }
  if (firstName) {
    return firstName.charAt(0).toUpperCase();
  }
  if (lastName) {
    return lastName.charAt(0).toUpperCase();
  }
  return null;
}

function isActivePath(pathname: string, routeList: string[], { exact }: Readonly<{ exact: boolean }>) {
  return routeList.some((route) => (exact ? pathname === route : pathname.startsWith(route)));
}

function NavigationMenu({ user }: Readonly<{ user: CurrentUserFieldsFragment | null }>) {
  const { t, i18n } = useTranslation();
  const { pathname } = useLocation();
  const router = useRouter();

  const handleClick = async (e: React.MouseEvent<HTMLAnchorElement>) => {
    e.preventDefault();
    await router.push(e.currentTarget.href);
  };

  return (
    <Header.NavigationMenu aria-label={t("navigation:navigation")}>
      {menuItemList.map((item) => {
        if (item.requireLogin && !user) {
          return null;
        }
        if (!pathname) {
          return undefined;
        }
        const localisationString = i18n.language === "fi" ? "" : getLocalizationLang(i18n.language);
        const isActive = isActivePath(pathname, item.routes, { exact: item.exact ?? false });

        return (
          <Header.Link
            key={item.label}
            label={t(item.label)}
            href={
              getLocalizationLang(i18n.language) === "fi" ? item.routes[0] : `/${localisationString}${item.routes[0]}`
            }
            onClick={handleClick}
            className={isActive ? "active" : ""}
            wrapperClassName={isActive ? "active-wrapper" : ""}
            aria-current={isActive}
          />
        );
      })}
    </Header.NavigationMenu>
  );
}

function ActionBar({ profileLink }: NavigationProps) {
  const { t, i18n } = useTranslation();
  const { isAuthenticated, user } = useSession();
  const { firstName, lastName } = user ?? {};

  const userName = constructName(firstName, lastName);
  const userInitials = constructInitials(firstName, lastName);

  return (
    <Header.ActionBar
      title={t("common:applicationName")}
      titleAriaLabel={t("common:applicationName")}
      frontPageLabel={t("common:gotoFrontpage")}
      titleStyle={TitleStyleType.Bold}
      titleHref={env.NEXT_PUBLIC_BASE_URL ?? "/"}
      openFrontPageLinksAriaLabel={t("common:applicationName")}
      logo={<Logo size={LogoSize.Large} />}
      logoAriaLabel={t("common:helsinkiCity")}
      menuButtonLabel={t("navigation:navigation")}
    >
      <Header.LanguageSelector aria-label={t("navigation:languageSelection")} />
      {isAuthenticated ? (
        <Header.ActionBarItem fixedRightPosition id="user-menu" label={userName} avatar={userInitials ?? <IconUser />}>
          {!user?.isAdAuthenticated && (
            <a href={profileLink} target="_blank" rel="noopener noreferrer">
              {t("navigation:profileLinkLabel")}
              <IconLinkExternal />
            </a>
          )}
          <button type="button" aria-label={t("common:logout")} onClick={() => signOut()}>
            {t("common:logout")}
            <IconSignout />
          </button>
        </Header.ActionBarItem>
      ) : (
        <Header.ActionBarButton
          fixedRightPosition
          label={t("common:login")}
          onClick={(e) => {
            e.preventDefault();
            signIn({
              language: getLocalizationLang(i18n.language),
              returnUrl: window.location.href,
              client: "customer",
            });
          }}
          id="login"
          icon={<IconKey />}
        />
      )}
    </Header.ActionBar>
  );
}

export function Navigation({ profileLink }: NavigationProps) {
  const { t, i18n } = useTranslation();
  const { user } = useSession();
  const router = useRouter();

  const languageOptionList: LanguageOption[] = [
    { label: t("navigation:languages.fi"), value: getLocalizationLang("fi") },
    { label: t("navigation:languages.sv"), value: getLocalizationLang("sv") },
    { label: t("navigation:languages.en"), value: getLocalizationLang("en") },
  ];

  const languageChangeHandler = async (language: string) => {
    await i18n.changeLanguage(language);
    await router.push(router.pathname, router.asPath, { locale: language });
  };

  return (
    <Wrapper>
      <Header
        onDidChangeLanguage={languageChangeHandler}
        defaultLanguage={router.locale}
        languages={languageOptionList}
      >
        <ActionBar profileLink={profileLink} />
        <NavigationMenu user={user ?? null} />
      </Header>
    </Wrapper>
  );
}
