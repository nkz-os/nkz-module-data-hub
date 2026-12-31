import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { canManageIntegrations, shownView } from '../integrationsAccess';

const withRoles = (...roles: string[]) => (role: string) => roles.includes(role);

describe('who sees the Integrations view', () => {
  it('the organisation administrator and the platform administrator do', () => {
    expect(canManageIntegrations(withRoles('TenantAdmin'))).toBe(true);
    expect(canManageIntegrations(withRoles('PlatformAdmin'))).toBe(true);
    expect(canManageIntegrations(withRoles('Farmer', 'TenantAdmin'))).toBe(true);
  });

  it('nobody else does, and an unknown session does not either', () => {
    expect(canManageIntegrations(withRoles('Farmer'))).toBe(false);
    expect(canManageIntegrations(withRoles())).toBe(false);
    expect(canManageIntegrations(undefined)).toBe(false);
  });

  it('the Integrations view falls back to the canvas for who may not see it', () => {
    expect(shownView('integrations', false)).toBe('canvas');
    expect(shownView('integrations', true)).toBe('integrations');
    expect(shownView('lab', false)).toBe('lab');
    expect(shownView('canvas', false)).toBe('canvas');
  });
});

describe('dashboard', () => {
  const here = dirname(fileURLToPath(import.meta.url));
  const dashboard = readFileSync(join(here, '..', '..', 'slots', 'DataHubDashboard.tsx'), 'utf8');
  const page = readFileSync(join(here, '..', '..', 'DataHubPage.tsx'), 'utf8');

  it('paints the Integrations tab only when the page says the user may manage them', () => {
    expect(dashboard).toMatch(/\{canManageIntegrations && \(\s*<button[^>]*?onClick=\{\(\) => setMainView\('integrations'\)\}/s);
    expect(dashboard).toContain('canManageIntegrations = false');
    expect(dashboard).toContain('shownView(wantedView, canManageIntegrations)');
  });

  it('the page takes the answer from the session roles', () => {
    expect(page).toContain('canManageIntegrations(hasRole)');
    expect(page).toContain('canManageIntegrations={mayManageIntegrations}');
  });
});
