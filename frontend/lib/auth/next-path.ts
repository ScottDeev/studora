export const HOME_PATH = "/dashboard";

/**
 * Where to go after signing in. Only same-site paths are allowed, so a crafted link
 * like /login?next=https://evil.example can't send the user off-site.
 */
export function safeNextPath(raw: string | null | undefined): string {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//") || raw.startsWith("/\\")) return HOME_PATH;
  return raw;
}

/** The sign-in URL that brings the user back to `pathname` afterwards. */
export function loginHref(pathname: string): string {
  return pathname === HOME_PATH ? "/login" : `/login?next=${encodeURIComponent(pathname)}`;
}
