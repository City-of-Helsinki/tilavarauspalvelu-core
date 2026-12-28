import React from "react";
import { useTranslation } from "next-i18next/pages";
import Head from "next/head";

type LayoutProps = Readonly<{
  children: React.ReactNode;
  version: string;
}>;
// NOTE for now this is just the header for now
// should include html layout but it's all client routed so can't include in next page
export function Layout({ children, version }: LayoutProps) {
  const { t } = useTranslation();
  return (
    <>
      <Head>
        <title>{t("common:applicationName")}</title>
        <meta name="theme-color" content="#000000" />
        <meta name="description" content={t("common:applicationName")} />
        <meta name="keywords" content="" />
        <meta name="version" content={version} />
        <meta property="og:image" content="https://www.hel.fi/static/public/helsinki_tunnus_musta.png" />
      </Head>
      {children}
    </>
  );
}
