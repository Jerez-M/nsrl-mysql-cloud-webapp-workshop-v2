-- NSRL MySQL 8.4 Least-Privilege Users with SSL / X.509 Enforcement
-- Replace <DB_NAME> (e.g., jj_nsrl) and use passwords generated and stored in AWS Secrets Manager.
-- Never commit real passwords to Git.

-- 1. Read-only application query user (enforces TLSv1.2/TLSv1.3 on Amazon RDS MySQL)
CREATE USER IF NOT EXISTS 'nsrl_app_user'@'%'
  IDENTIFIED BY '<RETRIEVE_OR_STORE_IN_SECRETS_MANAGER>'
  REQUIRE SSL;

GRANT SELECT ON jj_nsrl.* TO 'nsrl_app_user'@'%';

-- 2. ETL / CI-CD data loader user (enforces TLSv1.2/TLSv1.3 on Amazon RDS MySQL)
CREATE USER IF NOT EXISTS 'nsrl_loader_user'@'%'
  IDENTIFIED BY '<RETRIEVE_OR_STORE_IN_SECRETS_MANAGER>'
  REQUIRE SSL;

GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER, CREATE VIEW
  ON jj_nsrl.* TO 'nsrl_loader_user'@'%';

-- 3. Optional: Client X.509 user-certificate enforcement (for self-managed MySQL / RDS Custom
--    where the server's ssl_ca is configured to trust your custom client CA).
-- CREATE USER IF NOT EXISTS 'nsrl_cert_user'@'%'
--   IDENTIFIED BY '<RETRIEVE_OR_STORE_IN_SECRETS_MANAGER>'
--   REQUIRE X509;
-- GRANT SELECT ON jj_nsrl.* TO 'nsrl_cert_user'@'%';

FLUSH PRIVILEGES;

-- Verify TLS requirement and grants:
SELECT user, host, ssl_type FROM mysql.user WHERE user IN ('nsrl_app_user', 'nsrl_loader_user');
SHOW STATUS WHERE Variable_name IN ('Ssl_version', 'Ssl_cipher');
