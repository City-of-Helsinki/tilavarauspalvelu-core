import type { Control, FieldValues, Path, UseControllerProps } from "react-hook-form";
import styled from "styled-components";
import { ControlledNumberFilter } from "./NumberFilter";

const RangeContrainer = styled.div`
  display: grid;
  grid-template-columns: 1fr 1fr;
  text-align: center;
`;

type RangeNumberFilterProps = {
  label: string;
  minName: string;
  maxName: string;
  isInteger: boolean;
};

function RangeWrapper({ label, children }: Readonly<{ label: string; children: React.ReactNode }>): React.ReactElement {
  return (
    <div>
      <div>{label}</div>
      <RangeContrainer>{children}</RangeContrainer>
    </div>
  );
}

type ControlledRangeNumberFilterProps<T extends FieldValues> = Readonly<
  Omit<UseControllerProps<T>, "name"> &
    Omit<RangeNumberFilterProps, "minName" | "maxName"> & {
      minName: Path<T>;
      maxName: Path<T>;
      control: Control<T>;
    }
>;

export function ControlledRangeNumberFilter<T extends FieldValues>({
  label,
  minName,
  maxName,
  control,
  isInteger,
}: ControlledRangeNumberFilterProps<T>): React.ReactElement {
  return (
    <RangeWrapper label={label}>
      {/* The schema puts the range error on the max field, so a change in the min field must validate it again */}
      <ControlledNumberFilter name={minName} control={control} isInteger={isInteger} deps={[maxName]} />
      <ControlledNumberFilter name={maxName} control={control} isInteger={isInteger} />
    </RangeWrapper>
  );
}
