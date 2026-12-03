# NSRL MySQL Cloud Web Application (CSCI 6907)

Private Amazon RDS MySQL 8.4 Multi-AZ database with synchronous Standby DB, DB Subnet Group, AWS Secrets Manager (Admin + least-privilege `nsrl_app_user` and `nsrl_loader_user`), TLSv1.3 encryption, GitHub Actions CI, Docker Jenkins CD, versioned Amazon S3 artifact delivery, EC2 Python/Flask/Gunicorn Web App Server, and Multi-AZ Failover + Manual Snapshot DR verification.

## Quick Start

1. Run local unit tests:
   ```bash
   python3 -m pip install -r requirements.txt
   python3 -m unittest discover -s tests -v
   ```
2. Follow `NSRL_MySQL_Cloud_WebApp_Guide.docx` for complete step-by-step student instructions covering:
   - Private GitHub repository setup & cloning
   - DB Subnet Group & RDS MySQL 8.4 Multi-AZ Standby creation
   - AWS Secrets Manager for admin and non-admin database users (`scripts/manage_users.py`, `sql/create_users_ssl.sql`)
   - Jenkins installation, GitHub Deploy Key, and Build with Parameters
   - Connecting with MySQL Workbench, DBeaver Community Edition, AWS Secrets Manager, and SSL/X.509 certificates
   - EC2 Python Web App access via SSM port forwarding, Multi-AZ failover, and Snapshot DR
