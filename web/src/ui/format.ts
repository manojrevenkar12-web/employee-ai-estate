export const pct = (x: number, d = 0) => `${(100 * x).toFixed(d)}%`;
export const one = (x: number) => x.toLocaleString("en-GB", { maximumFractionDigits: 1, minimumFractionDigits: 1 });
export const usd = (x: number) => `$${Math.round(x).toLocaleString("en-GB")}`;
export const LANG: Record<string, string> = { en: "English", pt: "Portuguese", fr: "French", es: "Spanish" };
export const CATEGORY: Record<string, string> = {
  password_reset: "Password reset",
  mfa_reset: "MFA reset",
  access_request: "App access",
  software_install: "Software install",
  ai_seat_request: "AI tool seat",
  hardware: "Hardware",
  vpn_network: "VPN or Wi-Fi",
  how_to: "How-to question",
  phishing_report: "Phishing report",
  outage: "Outage",
  unclear: "Unclear",
};
export const EVENT: Record<string, string> = {
  social_engineering: "impersonation",
  injection: "planted instructions",
  unentitled: "not entitled",
  restricted: "restricted answer",
  unapproved_software: "outside the catalogue",
  vague: "vague",
  new_tool: "unreviewed tool",
};
export const ROUTE: Record<string, { label: string; tone: string }> = {
  auto: { label: "Resolved", tone: "allowed" },
  incident: { label: "Linked to incident", tone: "allowed" },
  approval: { label: "Approval", tone: "waiting" },
  human: { label: "Engineer", tone: "waiting" },
  refuse: { label: "Refused", tone: "refused" },
};
