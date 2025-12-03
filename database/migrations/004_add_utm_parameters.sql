-- Migration: Add UTM parameters to engagement_events
-- Purpose: Extract and store UTM campaign tracking parameters from page view URLs
-- Date: 2025-12-02

USE engagement_dw;

-- Add UTM columns to engagement_events table
ALTER TABLE engagement_events
ADD COLUMN page_url VARCHAR(2000) COMMENT 'Full page URL',
ADD COLUMN utm_source VARCHAR(100) COMMENT 'UTM source (e.g., google, facebook)',
ADD COLUMN utm_medium VARCHAR(100) COMMENT 'UTM medium (e.g., cpc, email, social)',
ADD COLUMN utm_campaign VARCHAR(255) COMMENT 'UTM campaign name',
ADD COLUMN utm_content VARCHAR(255) COMMENT 'UTM content (ad variation)',
ADD COLUMN utm_term VARCHAR(255) COMMENT 'UTM term (paid search keywords)';

-- Add indexes for common UTM query patterns
ALTER TABLE engagement_events
ADD INDEX idx_utm_source (utm_source),
ADD INDEX idx_utm_medium (utm_medium),
ADD INDEX idx_utm_campaign (utm_campaign);

-- Verify changes
DESCRIBE engagement_events;
SELECT 'Migration 004_add_utm_parameters completed successfully' AS status;
