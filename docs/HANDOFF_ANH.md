# GROUP 17 - APPLICATION & CONTAINER SECURITY HANDOFF

## 1. Project Overview

Project: Automated CI/CD Pipeline with Code Quality
and Security on Ubuntu Linux.

Role: Application & Container Security Specialist
Branch: Ánh
Last updated: December 2, 2026

Repository:
https://github.com/Linh1310/Group17-DevOps-CI-CD-Pipeline

## 2. Application Development and Testing (A1)

Application: Node.js and Express Task Manager.

Main API endpoints:

- GET /health
- GET /api/tasks
- POST /api/tasks
- PATCH /api/tasks/:id/complete
- DELETE /api/tasks/:id

Run unit tests:

    cd app
    npm ci
    npm test

Verified results:

- Total tests: 8
- Passed: 8
- Failed: 0
- Exit code: 0

Application port: 8000
Health endpoint: /health

## 3. Docker Containerization (A2)

Original Dockerfile: docker/Dockerfile
Optimized Dockerfile: docker/Dockerfile.slim
Docker Compose: docker/compose.yaml

Build from the repository root:

    sudo docker build -f docker/Dockerfile.slim \
      -t group17-vku-task-manager:secure-v2 .

Container features:

- Multi-stage Docker build
- Minimal Alpine runtime
- Production dependencies
- Updated runtime packages
- Non-root execution (UID 1000, GID 1000)

Verified results:

- Node.js v22.23.5
- Health API: HTTP 200
- Task creation: HTTP 201
- Non-root execution: PASS
- Docker Compose configuration: PASS

The updated Compose configuration has been validated.
Runtime testing with the updated Compose is pending.

## 4. Docker Registry (A3)

Docker Hub repository:

    ngocanh090206/group17-vku-task-manager

Recommended image:

    ngocanh090206/group17-vku-task-manager:secure-v2

Registry digest:

    sha256:b73cbdfc766d11c90393ef032261b5e8c009842f2078636e9a47a805c7634349

Pull command:

    sudo docker pull \
      ngocanh090206/group17-vku-task-manager:secure-v2

Docker Hub push: PASS

The secure-v2 image passed the individual Security Gate.

## 5. Trivy Security Scanning (A4)

Trivy version: 0.76.2

Security scripts:

- security/scan-image.sh
- security/security-gate.sh

Generate JSON report:

    bash security/scan-image.sh IMAGE_NAME

Run Security Gate:

    bash security/security-gate.sh IMAGE_NAME

Offline mode:

    TRIVY_OFFLINE=true bash security/scan-image.sh IMAGE_NAME

    TRIVY_OFFLINE=true bash security/security-gate.sh IMAGE_NAME

Persistent database volume: trivy-cache

Offline mode requires an existing vulnerability database.
Check database freshness before scanning.

Database update: December 2, 2026, 07:01:58 UTC.

Reports are stored in security/reports/.

## 6. Security Gate Demonstration (A5)

Individual security policy:
Reject all detected HIGH and CRITICAL vulnerabilities.

Exit codes:

- 0: PASS
- 1: Vulnerabilities detected
- 2: Handled scan execution error

Any non-zero exit code must block publishing and deployment.

### FAIL Scenario

Image:

    ngocanh090206/group17-vku-task-manager:secure-v1

Command:

    TRIVY_OFFLINE=true bash security/security-gate.sh \
      ngocanh090206/group17-vku-task-manager:secure-v1

Verified results:

- HIGH: 7
- CRITICAL: 0
- Security Gate: FAIL
- Exit code: 1

Evidence:

    security/reports/ngocanh090206_group17-vku-task-manager_secure-v1-20261202-180048.json

Do not deploy secure-v1.
Retain it only for the failure demonstration.

### PASS Scenario

Image:

    ngocanh090206/group17-vku-task-manager:secure-v2

Command:

    TRIVY_OFFLINE=true bash security/security-gate.sh \
      ngocanh090206/group17-vku-task-manager:secure-v2

Verified results:

- HIGH: 0
- CRITICAL: 0
- Security Gate: PASS
- Exit code: 0

Evidence:

    security/reports/group17-vku-task-manager_secure-v2-20261202-175811.json

Both scripts passed individual offline PASS/FAIL testing.
Scan results may change when the database is updated.

## 7. Container Optimization and Remediation (A6)

Docker Disk Usage:

| Image | Disk Usage |
|-------|------------|
| Original image | 244 MB |
| Previous optimized image | 200 MB |
| Patched secure-v2 | 210 MB |

Final reduction: 34 MB
Percentage reduction: approximately 13.93%

Security remediation:

- Upgrade Alpine runtime packages.
- Update vulnerable runtime dependencies.
- Reduce detected HIGH findings from 7 to 0.
- Maintain non-root execution.
- Maintain application health and API functionality.

Updated packages include:

- busybox
- busybox-binsh
- ssl_client
- libcrypto3
- libssl3

Optimization techniques:

- Multi-stage Docker build
- Minimal Alpine runtime
- Production dependencies
- .dockerignore
- Non-root execution

## 8. Handoff to Linh - CI/CD Integration

Suggested pipeline stages:

1. Checkout source code.
2. Install dependencies using npm ci.
3. Run npm test.
4. Run SonarQube quality analysis.
5. Build image using docker/Dockerfile.slim.
6. Run Trivy scanning and Security Gate.
7. Archive JSON reports, including failed scans.
8. Push approved image to Docker Hub.
9. Trigger deployment.
10. Verify application health.

Requirements:

- Node.js and npm
- Docker access on Jenkins agent
- Docker Hub credentials
- Trivy Docker image
- jq
- Network access for vulnerability database updates

The security scripts currently invoke sudo docker.
Configure Jenkins Docker permissions securely.

Scan the exact image that will be published and deployed.
Any rebuilt image must be rescanned.

Jenkins integration, SonarQube, online scanning,
and scan-error handling require further testing.

## 9. Handoff to Phat - Secure Deployment

Recommended image:

    ngocanh090206/group17-vku-task-manager:secure-v2

Application port: 8000
Health endpoint: /health
Expected health status: HTTP 200

Deployment requirements:

- Pull only an approved image.
- Verify the image digest.
- Verify health after deployment.
- Configure rollback to a known approved image.
- Never deploy secure-v1.

Production deployment, Nginx, SSH security,
firewall, rollback and notifications are handled
by the deployment team member.

## 10. Verification Summary

| Component | Result |
|-----------|--------|
| Unit tests | PASS - 8/8 |
| Optimized Docker build | PASS |
| Container health | PASS |
| Non-root execution | PASS |
| Docker Compose configuration | PASS |
| Docker Hub push | PASS |
| Security Gate FAIL demonstration | PASS |
| Security Gate PASS demonstration | PASS |
| JSON report generation | PASS |
| Vulnerability remediation | PASS |
| Jenkins integration | Pending team verification |
| Production deployment | Pending team verification |

## 11. Final Notes

Individual application development, containerization,
registry publishing, security scanning, optimization,
and vulnerability remediation have been completed.

The full CI/CD pipeline requires team integration testing.

Do not commit backup files, duplicate reports,
passwords, tokens, or private environment files.

Group 17 - Application & Container Security
