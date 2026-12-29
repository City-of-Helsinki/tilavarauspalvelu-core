import React, { useEffect, useState } from "react";
import type { ReactNode, RefObject } from "react";

type ShowWhenTargetInvisibleProps = Readonly<{
  target: RefObject<HTMLElement>;
  children: ReactNode;
}>;

export function ShowWhenTargetInvisible({ target, children }: ShowWhenTargetInvisibleProps): React.ReactElement {
  const [isVisible, setIsVisible] = useState(false);

  const onScroll = () => {
    const element = target?.current;
    setIsVisible(!!(element && element.getBoundingClientRect().bottom < 0));
  };

  useEffect(() => {
    window.removeEventListener("scroll", onScroll);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (!isVisible) return <> </>;

  return <> {children} </>;
}
