
# Group 17 - DevOps CI/CD Pipeline

## 1. Project Overview

This project demonstrates an automated CI/CD pipeline
with code quality and container security on Ubuntu Linux.

The sample application is a Task Manager developed
using Node.js and Express.

## 2. Application Features

- View tasks
- Create tasks
- Complete tasks
- Delete tasks
- Validate task input
- Application health monitoring

## 3. Technologies

- Ubuntu Linux
- Node.js and Express
- Docker and Docker Compose
- Docker Hub
- Trivy
- Git and GitHub
- Jenkins (CI/CD integration)
- SonarQube (code quality integration)

## 4. Project Structure

    app/
        src/
        tests/
        package.json
        package-lock.json

    docker/
        Dockerfile
        Dockerfile.slim
        compose.yaml

    security/
        scan-image.sh
        security-gate.sh
        reports/

    docs/
        HANDOFF_ANH.md

## 5. Install Dependencies

From the repository root:

    cd app
    npm ci

## 6. Run Application

From the app directory:

    node src/server.js

Application URL:

    http://localhost:8000

Health endpoint:

    http://localhost:8000/health

## 7. REST API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /health | Health check |
| GET | /api/tasks | List tasks |
| POST | /api/tasks | Create task |
| PATCH | /api/tasks/:id/complete | Complete task |
| DELETE | /api/tasks/:id | Delete task |

## 8. Unit Testing

From the repository root:

    cd app
    npm ci
    npm test

Direct test command:

    node --test tests/server.test.js

Verified test results:

- Total tests: 8
- Passed: 8
- Failed: 0
- Exit code: 0

The tests cover health monitoring, task creation,
listing, completion, deletion, input validation,
and missing-task error handling.

## 9. Docker Containerization

Build the optimized image from the repository root:

    sudo docker build -f docker/Dockerfile.slim \
      -t group17-vku-task-manager:secure-v2 .

Run a test container:

    sudo docker run -d \
      --name group17-secure-v2-test \
      -p 8003:8000 \
      group17-vku-task-manager:secure-v2

Use an available container name and port.

Health check:

    curl http://localhost:8003/health

Container security features:

- Multi-stage Docker build
- Minimal Alpine Linux runtime
- Production dependencies
- Updated runtime packages
- Non-root container execution
- Docker health check through Compose
- Docker build context optimization

## 10. Docker Registry

Docker Hub repository:

    ngocanh090206/group17-vku-task-manager

Approved image from the December 2, 2026 scan:

    ngocanh090206/group17-vku-task-manager:secure-v2

Pull the image:

    sudo docker pull \
      ngocanh090206/group17-vku-task-manager:secure-v2

Docker Hub:

https://hub.docker.com/r/ngocanh090206/group17-vku-task-manager

## 11. Security Scanning

Generate a Trivy JSON report:

    bash security/scan-image.sh \
      ngocanh090206/group17-vku-task-manager:secure-v2

Run the Security Gate:

    bash security/security-gate.sh \
      ngocanh090206/group17-vku-task-manager:secure-v2

Offline mode with an existing vulnerability database:

    TRIVY_OFFLINE=true bash security/security-gate.sh \
      ngocanh090206/group17-vku-task-manager:secure-v2

Security policy:

- Reject HIGH and CRITICAL vulnerabilities.
- Exit code 0: PASS
- Exit code 1: Vulnerabilities detected
- Exit code 2: Handled scan execution error

Any non-zero exit code must block subsequent
image publishing and deployment stages.

## 12. Security Results

Scan date: December 2, 2026
Scanner: Trivy 0.76.2

| Image | HIGH | CRITICAL | Result |
|-------|------|----------|--------|
| secure-v1 | 7 | 0 | FAIL |
| secure-v2 | 0 | 0 | PASS |

The results reflect the vulnerability database
available at the time of testing.

The secure-v1 image is retained only for
the Security Gate failure demonstration.

Images must be rescanned before deployment.

## 13. Container Optimization

Docker Disk Usage comparison:

| Image | Disk Usage |
|-------|------------|
| Original image | 244 MB |
| Previous optimized image | 200 MB |
| Patched secure-v2 image | 210 MB |

Final reduction: 34 MB (approximately 13.93%).

## 14. CI/CD Integration

Suggested pipeline stages:

1. Checkout source code
2. Install dependencies
3. Run unit tests
4. SonarQube quality analysis
5. Build Docker image
6. Trivy Security Gate
7. Push approved image
8. Deploy application
9. Verify application health

The full Jenkins pipeline must be integrated
and tested by the responsible team members.

## 15. Security Notes

- Do not commit passwords, tokens, or private keys.
- Do not deploy images that fail the Security Gate.
- Use the same scanned image for publishing and deployment.
- Keep the Trivy vulnerability database updated.
- Configure Docker permissions securely on Jenkins agents.

## 16. Handoff Documentation

See:

    docs/HANDOFF_ANH.md

Group 17 - Linux DevOps Project
