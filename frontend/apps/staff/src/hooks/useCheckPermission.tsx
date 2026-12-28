import { gql } from "@apollo/client";
import { useCheckPermissionsQuery } from "@gql/gql-types";
import type { UserPermissionChoice } from "@gql/gql-types";

export function useCheckPermission({
  units: unitList,
  permission,
  requireAll = false,
}: Readonly<{
  units: number[];
  permission: UserPermissionChoice;
  requireAll?: boolean;
}>) {
  const {
    data: permissionsData,
    loading,
    error,
  } = useCheckPermissionsQuery({
    variables: {
      permission,
      units: unitList,
      requireAll,
    },
  });

  const perms = permissionsData?.checkPermissions;

  return {
    hasPermission: perms?.hasPermission,
    isLoading: loading,
    error,
  };
}

export const CHECK_PERMISSIONS_QUERY = gql`
  query CheckPermissions($permission: UserPermissionChoice!, $units: [Int!], $requireAll: Boolean = false) {
    checkPermissions(permission: $permission, units: $units, requireAll: $requireAll) {
      hasPermission
    }
  }
`;
