import React from "react";
import { useTranslation } from "next-i18next/pages";
import { mapUrlPrefix } from "@/modules/const";

type UnitMapProps = Readonly<{
  tprekId: string;
  height?: string;
}>;

export const UnitMap = ({ tprekId, height = "480px" }: UnitMapProps): React.ReactElement | null => {
  const { t, i18n } = useTranslation();
  const mapUrl = `${mapUrlPrefix}${i18n.language}/embed/unit/${tprekId}`;
  return (
    <iframe title={t("reservationUnit:mapTitle")} style={{ border: "none", width: "100%", height }} src={mapUrl} />
  );
};
