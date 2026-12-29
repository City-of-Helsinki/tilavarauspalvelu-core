import React from "react";
import type { GetServerSidePropsContext } from "next";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import styled from "styled-components";
import { H2 } from "ui/src/styled";
import { KorosHeading, Heading } from "@/components/KorosHeading";
import { MainLander } from "@/components/MainLander";
import { useSession } from "@/hooks";
import { HERO_IMAGE_URL } from "@/modules/const";

const Ingress = styled(H2)`
  max-width: 44rem;
  margin: var(--spacing-3-xl) auto var(--spacing-2-xl);
  padding: 0 var(--spacing-xl);
  text-align: center;
  line-height: 1.8125rem;
`;

const CUSTOM_WELCOME_USERNAME_SET = new Set([
  "u-gptwmnqqnjahlfj2uas2glyx5a",
  "u-zwckoxj3abdandug5odsi3q2la",
  "u-sgw4gqziubgtpfmyl4fdfmn5ha",
]);

type IndexProps = Readonly<Awaited<ReturnType<typeof getServerSideProps>>["props"]>;
export default function Index({ rand }: IndexProps) {
  const { t } = useTranslation();

  const { user } = useSession();

  let headingString = t("mainLander:welcome");
  if (
    user != null &&
    CUSTOM_WELCOME_USERNAME_SET.has(user.username) &&
    rand < 0.1 // 10% chance
  ) {
    headingString = t("mainLander:welcomeCustom");
  }

  const name = user?.firstName;
  if (name) {
    headingString += `, ${name}`;
  }

  if (user == null) {
    return <MainLander />;
  }

  return (
    <div>
      <KorosHeading heroImage={HERO_IMAGE_URL}>
        <Heading>{headingString}!</Heading>
      </KorosHeading>
      <Ingress as="p">{t("mainLander:ingress")}</Ingress>
    </div>
  );
}

export async function getServerSideProps({ locale }: GetServerSidePropsContext) {
  return {
    props: {
      rand: Math.random(),
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}
