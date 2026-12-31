/**
 * Who may see the Integrations view (access keys for Power BI / Excel):
 * the organisation's administrator and the platform's. The server decides
 * on its own; this only keeps the view away from who cannot use it.
 */
export const INTEGRATIONS_ROLES = ['TenantAdmin', 'PlatformAdmin'] as const;

export function canManageIntegrations(hasRole: ((role: string) => boolean) | undefined): boolean {
  if (typeof hasRole !== 'function') return false;
  return INTEGRATIONS_ROLES.some((role) => hasRole(role));
}

export type MainView = 'canvas' | 'integrations' | 'lab';

/** The view to paint: Integrations falls back to the canvas for who may not see it. */
export function shownView(wanted: MainView, mayManage: boolean): MainView {
  return wanted === 'integrations' && !mayManage ? 'canvas' : wanted;
}
