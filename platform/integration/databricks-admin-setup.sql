-- Optional reference: agent.setup_databricks applies these grants automatically.
-- For manual setup, run as an administrator after assigning the principal to the workspace.
-- Replace <service-principal-application-id> with its application ID.
-- Enable the system schemas and allow this principal to use an appropriate SQL warehouse.
-- Existing grants are not revoked; review them separately to maintain read-only access.

GRANT USE CATALOG ON CATALOG system TO `<service-principal-application-id>`;
GRANT USE SCHEMA ON SCHEMA system.ai TO `<service-principal-application-id>`;
GRANT USE SCHEMA, SELECT ON SCHEMA system.compute TO `<service-principal-application-id>`;
GRANT USE SCHEMA, SELECT ON SCHEMA system.lakeflow TO `<service-principal-application-id>`;
GRANT USE SCHEMA, SELECT ON SCHEMA system.query TO `<service-principal-application-id>`;

-- Grant EXECUTE separately using the Databricks CLI; the administrator needs
-- MANAGE on system.ai:
-- databricks grants update mcp_service system.ai.genie_one_mcp \
--   --json '{"changes":[{"principal":"<service-principal-application-id>","add":["EXECUTE"]}]}'
