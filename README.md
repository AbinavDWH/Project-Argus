# Project Argus

**An engineering analytics and project insights platform.**

Project Argus aggregates development metrics, code quality data, and CI/CD pipeline statistics into a centralized, multi-page dashboard. By integrating with tools like SonarQube and utilizing asynchronous data ingestion, the platform calculates engineering velocity, analyzes code impact, and provides an AI-powered chat interface for executive-level project querying.

## Features

### Insights Dashboard
A comprehensive, multi-page web interface providing deep visibility into engineering health.
- **Analyze & Insights:** Visual breakdowns of code quality, technical debt, and repository metrics.
- **Pipelines & Reports:** Track CI/CD execution history, success rates, and deployment bottlenecks.
- **Team & Impact:** Monitor team contributions, velocity trends, and the blast radius of recent code changes.
- **Console & Config:** Administrative views for managing system integrations and data sources.

### Analytics Engine
A Python-based core engine designed to process raw development data into actionable metrics.
- **SonarQube Integration:** Native client for pulling static analysis and code coverage metrics.
- **AST Parsing:** Custom Abstract Syntax Tree parser to evaluate code complexity and structural changes.
- **Velocity Calculator:** Algorithms to track and forecast team engineering velocity over time.

### Data Ingestion Service
A Node.js microservice that handles asynchronous data collection from external development tools.
- **RabbitMQ Integration:** Message broker integration for reliable, decoupled data processing.
- **Identity & DB Management:** Secure handling of API tokens, user identities, and database persistence.

### Executive AI Chat
An intelligent assistant tailored for engineering leadership.
- Allows executives and managers to query project health, ask about pipeline failures, and request summaries of weekly engineering impact using natural language.

## Tech Stack

| Component | Technologies |
|---|---|
| **Frontend** | HTML5, JavaScript, CSS (Custom Multi-page Dashboard) |
| **Main Server** | Node.js (Express) |
| **Analytics Engine** | Python (AST, SonarQube API) |
| **Ingestion Service** | Node.js, RabbitMQ |
| **AI Chat** | Python |
| **Infrastructure** | Docker, Docker Compose |

## Architecture

Project Argus follows an event-driven, microservices-inspired architecture:

1. **Ingestion Layer:** The Node.js ingestion service connects to external tools (Git, CI/CD, SonarQube) and publishes raw telemetry to RabbitMQ.
2. **Processing Layer:** The Python Analytics Engine consumes messages, performs heavy computation (AST parsing, velocity math), and stores the derived insights.
3. **API & Presentation Layer:** The main Node.js server (`server.js`) serves the multi-page HTML frontend and acts as the API gateway.
4. **AI Layer:** The Executive AI Chat service queries the aggregated metrics to provide natural language answers to project stakeholders.

## Project Structure

```text
Project-Argus/
├── analytics-engine/      # Python analytics core (AST parsing, SonarQube, Velocity)
├── ingestion-service/     # Node.js microservice for async data ingestion via RabbitMQ
├── executive_ai_chat/     # Python-based AI chat application for executives
├── server.js              # Main Node.js backend server and API gateway
├── index.html             # Frontend entry point (Dashboard home)
├── analyze.html           # Code analysis and quality views
├── pipelines.html         # CI/CD pipeline tracking
├── impact.html            # Code change impact and blast radius metrics
├── team.html              # Team velocity and contribution metrics
├── console.html           # Administrative system console
├── config.html            # Integration and configuration settings
├── docker-compose.yml     # Container orchestration for local deployment
├── execbot.py             # Execution bot utility scripts
└── update_ui.py           # Script to automate UI updates
```

## Getting Started

### Prerequisites
- Docker and Docker Compose
- Node.js 18+ and Python 3.9+ (if running services locally without Docker)

### Running with Docker Compose (Recommended)
The easiest way to spin up the entire stack (including RabbitMQ and all microservices) is via Docker Compose.

```bash
# Clone the repository
git clone https://github.com/AbinavDWH/Project-Argus.git
cd Project-Argus

# Start all services
docker-compose up --build
```

### Running Locally (Manual Setup)

**1. Start the Message Broker**
Ensure RabbitMQ is running locally or via Docker:
```bash
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:3-management
```

**2. Start the Ingestion Service**
```bash
cd ingestion-service
npm install
node index.js
```

**3. Start the Analytics Engine**
```bash
cd analytics-engine
pip install -r requirements.txt
python main.py
```

**4. Start the Main Server**
```bash
# In the root directory
npm install
node server.js
```
*The dashboard will typically be available at `http://localhost:3000` (or the port defined in your server configuration).*
