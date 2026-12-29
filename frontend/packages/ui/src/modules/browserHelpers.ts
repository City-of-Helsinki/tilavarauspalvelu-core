import { getCookie } from "typescript-cookie";
import { z } from "zod";
import { CsrfTokenNotFound, NotBrowserError } from "./errors";
import { isBrowser } from "./helpers";
import { getSignOutUrl, getSignInUrl, removeTrailingSlash } from "./urlBuilder";
import type { LocalizationLanguages, UserTypeChoice } from "./urlBuilder";

/// HDS components can pass an event here, so accept only a url string.
function cleanupUrlParam(url: unknown): string | undefined {
  if (typeof url === "string" && url.length > 0) {
    return z.url().safeParse(url).data ?? undefined;
  }
  return undefined;
}

/// Opens the sign in dialog. After the sign in, the user returns to returnUrl or to the current url.
/// Throws if called on the server.
export function signIn({
  language,
  client,
  returnUrl,
}: {
  language: LocalizationLanguages;
  client: UserTypeChoice;
  returnUrl?: unknown;
}) {
  if (!isBrowser) {
    throw new NotBrowserError("singIn requires window.location.href");
  }
  const returnUrlParam = cleanupUrlParam(returnUrl);
  const returnTo = returnUrlParam ?? window.location.href;
  window.location.href = getSignInUrl({
    language,
    callBackUrl: returnTo,
    client,
  });
}

export const isTouchDevice = (): boolean => isBrowser && window?.matchMedia("(any-hover: none)").matches;

/// Signs the user out and redirects to /auth/logout/ after the backend ends the session.
/// Throws if called on the server.
/// @param appUrlBasePath - base path of the app, if it is not at the host root
export function signOut(appUrlBasePath = "") {
  if (!isBrowser) {
    throw new NotBrowserError("singOut requires window.location.href");
  }
  const url = new URL(window.location.href);
  const logoutUrl = getSignOutUrl();
  const csrfToken = getCookie("csrftoken");
  const logoutPath = "/auth/logout/";
  const origin = url.origin;
  const returnUrlBase = `${removeTrailingSlash(origin)}${removeTrailingSlash(appUrlBasePath)}`;
  const returnUrl = `${returnUrlBase}${logoutPath}`;
  if (!csrfToken) {
    throw new CsrfTokenNotFound();
  }

  // Submit a form, because fetch cannot follow the redirects after the Django logout.
  const form = document.createElement("form");
  form.method = "POST";
  form.action = logoutUrl;
  form.style.display = "none";
  addFormParam(form, "csrfmiddlewaretoken", csrfToken);
  addFormParam(form, "redirect_to", returnUrl);
  document.body.appendChild(form);
  form.submit();
  document.body.removeChild(form);
}

function addFormParam(form: HTMLFormElement, name: string, value: string): void {
  const input = document.createElement("input");
  input.type = "hidden";
  input.name = name;
  input.value = value;
  form.appendChild(input);
}

export function isWindowVisible(): boolean {
  return isBrowser && document.visibilityState === "visible";
}

export function initialiseLogWrite() {
  // This writer works only in the browser. Node.js needs a real transport.
  if (typeof window !== "undefined") {
    // @ts-expect-error -- ROARR is not in the globalThis type
    globalThis.ROARR = globalThis.ROARR ?? {};
    // @ts-expect-error -- ROARR is not in the globalThis type
    globalThis.ROARR.write = (message: string) => {
      const result = LogMessageSchema.safeParse(JSON.parse(message));
      if (result.success) {
        const { message: msg, context } = result.data;
        const { logLevel, query, variables, type, operationName: _, ...rest } = context;
        const css = getCSSPerLogLevel(logLevel);
        const hasContext = !isEmpty(rest);
        const contextString = hasContext ? `\nwith context: ${JSON.stringify(rest)}` : "";
        const queryString = query != null ? `\n${query}` : "";
        const variablesString = variables != null ? `\nwith variables: ${variables}` : "";
        // oxlint-disable-next-line no-console
        console.log(
          `%c${formatLogLevel(logLevel)}: ${type ?? ""} ${msg}${queryString}${variablesString}${contextString}`,
          css
        );
      }
    };
  }
}

function isEmpty(obj: object) {
  return Object.keys(obj).length === 0;
}

const LogMessageSchema = z.object({
  context: z.looseObject({
    logLevel: z.number(),
    query: z.string().optional(),
    type: z.string().optional(),
    operationName: z.string().optional(),
    variables: z.string().optional(),
  }),
  message: z.string(),
});

function formatLogLevel(logLevel: number): string {
  if (logLevel >= 50) {
    return "ERROR";
  } else if (logLevel >= 40) {
    return "WARN";
  } else if (logLevel >= 20) {
    return "INFO";
  } else if (logLevel >= 10) {
    return "TRACE";
  }
  return "DEBUG";
}

function getCSSPerLogLevel(logLevel: number): string {
  if (logLevel >= 50) {
    return `background-color: crimson; color: black;`;
  } else if (logLevel >= 40) {
    return `background-color: darkorange; color: black;`;
  } else if (logLevel >= 20) {
    return `background-color: deepskyblue; color: black;`;
  } else if (logLevel >= 10) {
    return `background-color: lightskyblue; color: black;`;
  }
  return "";
}
