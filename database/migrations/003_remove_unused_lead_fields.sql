-- Migration: Remove unused lead fields
-- Date: 2024-12-02
-- Description: Remove hs_persona, hs_lead_status, hs_email_optout columns (not used or low fill rate in HubSpot)

-- Drop unused columns
ALTER TABLE leads
DROP COLUMN IF EXISTS hs_persona,
DROP COLUMN IF EXISTS hs_lead_status,
DROP COLUMN IF EXISTS hs_email_optout;

-- Drop index if exists
DROP INDEX IF EXISTS idx_leads_optout ON leads;

-- Verify changes
DESCRIBE leads;
