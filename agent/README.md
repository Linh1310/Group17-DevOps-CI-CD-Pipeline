# Smart Ops Agent - Group 17

## Overview

An offline, rule-based DevOps operations agent
built with the Python 3 Standard Library.

## Features

- Application health monitoring
- Container status monitoring
- Four-step recovery workflow
- Automatic self-healing
- Command allowlist and blocklist
- Human-in-the-loop approval
- Kill-Switch
- Circuit Breaker: 3 executions per 120 seconds
- Command audit trail and security alerts
- Light and Dark Dashboard

## Requirements

- Ubuntu Linux
- Python 3
- Docker
- Permission to access Docker
- Local TaskFlow Pro container image

## Sandbox Setup

Run from the project root directory.

Build the application image if needed:

    docker build -f docker/Dockerfile.slim \
      -t group17-agent-local .

Create the test container if it does not already exist:

    docker run -d \
      --name group17-agent-test \
      -p 127.0.0.1:8090:8000 \
      group17-agent-local

Verify application health:

    curl http://127.0.0.1:8090/health

## Start Agent

Ensure port 8085 is available.

    python3 agent/server.py

Open:

    http://localhost:8085

## Demonstration

Demo 1: Application self-healing.
Use AUTO mode and manually stop only the test container.

Demo 2: Simulated suspicious command blocking.

Demo 3: Simulated high-risk command requiring approval.
Reject the deployment request during sandbox testing.

## Safety

The Agent binds to localhost and targets only
group17-agent-test by default.

The sandbox executor permits only start and restart
commands for the test container.

Production deployment commands are not permitted.

The Kill-Switch prevents new executions but does
not guarantee cancellation of an existing process.

Restarting the application may clear in-memory tasks.
Audit logs are stored in memory.

The dashboard is intended for local demonstrations,
not public or production exposure.

No external AI API or LLM is required.

## Team

Nguyen Ngo Khanh Linh
Tran Thi Ngoc Anh
Nguyen Dinh Phat

Vietnam-Korea University of Information
and Communication Technology (VKU)
