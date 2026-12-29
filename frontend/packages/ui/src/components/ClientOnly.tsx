import React, { useEffect, useState } from "react";

export function ClientOnly({ children }: Readonly<{ children: React.ReactNode }>): React.ReactNode {
  const [isMounted, setIsMounted] = useState(false);

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- hydration bypass
    setIsMounted(true);
  }, []);

  if (!isMounted) {
    return null;
  }

  return children;
}
