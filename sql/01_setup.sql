-- 01_setup.sql
-- Creates the database, schema, and stages for the Document Intelligence app.
-- Assumes TCH_SANDBOX_ROLE with appropriate permissions already exists.

USE ROLE TCH_SANDBOX_ROLE;
USE WAREHOUSE EXPLORER_XS_WH;

CREATE DATABASE IF NOT EXISTS DOC_INTEL_DEMO;
CREATE SCHEMA IF NOT EXISTS DOC_INTEL_DEMO.DEMO;
USE SCHEMA DOC_INTEL_DEMO.DEMO;

CREATE OR REPLACE STAGE DOC_INTEL_STAGE
    DIRECTORY = (ENABLE = TRUE)
    ENCRYPTION = (TYPE = 'SNOWFLAKE_SSE');

CREATE OR REPLACE STAGE DOC_INTEL_IMAGES
    DIRECTORY = (ENABLE = TRUE)
    ENCRYPTION = (TYPE = 'SNOWFLAKE_SSE');

-- After running this script:
-- 1. Navigate to Databases > DOC_INTEL_DEMO > DEMO > Stages > DOC_INTEL_STAGE in Snowsight
-- 2. Click "+ Files" and upload your PDF documents
-- 3. Run: ALTER STAGE DOC_INTEL_STAGE REFRESH;
