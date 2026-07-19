# Project Specification: Engineering Intelligence & Talent Density Platform

## 1. Executive Summary
**The Problem:** Engineering performance reviews are highly subjective, prone to recency bias, and rely on managers manually aggregating data. Furthermore, traditional metrics (Lines of Code, commit counts) incentivize toxic behaviors and fail to identify the "force multipliers" who actually keep the codebase healthy.
**The Solution:** An automated, AI-assisted Engineering Intelligence Platform. This system ingests telemetry from the DevOps toolchain (Git, Jira, CI/CD), analyzes *impact* rather than *volume*, and uses LLMs to generate objective performance dossiers. 
**The Golden Rule:** The system provides data and recommendations to human managers; **the AI never makes the final promotion or termination decision.**

---

## 2. Core Features & Scope (What to Build)

### A. Telemetry Ingestion & Normalization
*   Automated ingestion of Git commits, Pull Requests, Jira tickets, and CI/CD build logs.
*   Data anonymization (mapping real names to internal UUIDs) to prevent AI bias.

### B. Anti-Gaming Analytics Engine
*   **AST-based Code Analysis:** Measures actual logic changes, ignoring whitespace, comments, and auto-generated boilerplate.
*   **Complexity Tracking:** Monitors if a developer's work increases or decreases the overall cyclomatic complexity of the codebase.
*   **Defect Injection Rate:** Cross-references merged PRs with subsequent bug reports to measure code quality.

### C. AI Context & Evaluation Layer (RAG Pipeline)
*   **PR Sentiment Analysis:** Evaluates PR comments to identify mentorship and collaboration vs. toxic blocking.
*   **Automated "Brag Documents":** Generates quarterly impact reports summarizing business value, architectural decisions, and team unblocking.
*   **Context Blindspot Detection:** Flags when a developer's velocity drops due to systemic firefighting (e.g., on-call incidents) rather than low effort.

### D. Human-in-the-Loop (HITL) Dashboard
*   Visual scatter plots mapping *Velocity* vs. *Quality*.
*   Drill-down capabilities for managers to view the exact PRs, commits, and AI rationale behind any score.

---

## 3. Implementation Guide (How to Build It)

### Phase 1: Data Ingestion & Infrastructure
1.  **Event Bus Setup:** Deploy Apache Kafka or RabbitMQ. Configure GitHub/GitLab and Jira webhooks to push events (PR opened, commit pushed, ticket moved) to the bus.
2.  **Identity Resolution:** Build a service that maps Git usernames and Jira emails to a secure internal `employee_uuid`.
3.  **Data Lake:** Store raw webhook payloads in a time-series database (e.g., TimescaleDB) or document store (MongoDB) for historical querying.

### Phase 2: The Analytics Engine (Python/Go)
1.  **AST Parsing:** Use `tree-sitter` to parse code diffs. Calculate the delta of actual executable logic.
2.  **Quality Metrics:** Integrate SonarQube API. Track the delta in code smells and test coverage per PR.
3.  **Velocity Calculation:** Calculate story points completed per sprint, but apply a "squashed commit" filter (ignore 50 micro-commits for one feature).

### Phase 3: AI & RAG Pipeline
1.  **Vector Database:** Set up `pgvector` or Pinecone. Chunk and embed PR descriptions, commit messages, and Jira ticket details.
2.  **Agent Architecture (LangChain/LlamaIndex):**
    *   *Agent 1 (Quality):* Queries vector DB for a dev's PRs, analyzes the diffs for complexity.
    *   *Agent 2 (Collaboration):* Queries PR comments, classifies intent (mentorship vs. pedantic).
3.  **Prompt Engineering:** Strictly instruct the LLM via system prompts to output structured JSON and to explicitly state its confidence level.

### Phase 4: Frontend Dashboard (Next.js/React)
1.  **UI Framework:** Build a Next.js app with Tailwind CSS.
2.  **Visualizations:** Use `Recharts` or `Chart.js`. Build the "Impact Matrix" (X-axis: Story Points, Y-axis: Bug Injection Rate).
3.  **RBAC (Role-Based Access Control):** Implement strict access controls. Junior devs see only their own data; Engineering Managers see their team; Directors see aggregate trends.

---

## 4. Key Difficulties & Mitigation Strategies

Building this system is 20% coding and 80% managing technical, social, and legal edge cases.

| Category | The Difficulty / Risk | The Mitigation / Patch |
| :--- | :--- | :--- |
| **Social / Cultural** | **Developer Revolt (Goodhart's Law):** Devs realize they are being tracked and start gaming the metrics (e.g., committing garbage code to inflate LOC, refusing to review PRs to save time). | **Transparency & Impact over Volume:** Make the metrics open-source internally. Explicitly exclude LOC from all calculations. Measure *outcomes* (bugs fixed, CI time reduced) not *outputs*. |
| **Technical** | **Data Silos & API Rate Limits:** GitHub and Jira APIs have strict rate limits. Polling them constantly will get your company IP banned. | **Event-Driven Architecture:** Rely entirely on Webhooks for real-time data. Use polling *only* for nightly batch backfills. Implement exponential backoff and dead-letter queues. |
| **AI / LLM** | **Hallucinations & Context Loss:** The AI misinterprets a complex legacy hack as "bad code" and recommends laying off the senior dev who maintains it. | **Human-in-the-Loop (HITL):** The AI must *always* provide citations (links to the exact PR/Commit). The UI must force the manager to review the raw evidence before accepting the AI's recommendation. |
| **Legal / Ethical** | **Wrongful Termination Lawsuits:** An employee is fired based on the dashboard's data, sues the company, and discovery reveals the AI was biased or the data was flawed. | **Advisory Only:** Legally classify the tool as "managerial assistance software." Ensure the final HR action is signed off by a human, documented with human reasoning, and complies with local labor laws. |
| **Security** | **PII Leakage to LLMs:** Sending raw code and employee names to OpenAI/Anthropic APIs violates data privacy policies. | **Local Anonymization & Open Source Models:** Strip all PII before data hits the vector DB. For highly sensitive codebases, host a local LLM (e.g., Llama-3 70B via vLLM) so no code leaves the company VPC. |

---

## 5. Development Roadmap

### Milestone 1: The "Dumb" Dashboard (Weeks 1-3)
*   **Goal:** Prove data ingestion works.
*   **Deliverable:** A dashboard that accurately shows commit frequency, Jira ticket status, and basic PR merge times per developer. No AI yet.

### Milestone 2: The Anti-Gaming Engine (Weeks 4-6)
*   **Goal:** Shift from volume to impact.
*   **Deliverable:** Integrate AST parsing. Filter out boilerplate. Implement the "Defect Injection" tracker. Replace the "Most Commits" leaderboard with the "Velocity vs. Quality" scatter plot.

### Milestone 3: AI Context & Dossiers (Weeks 7-10)
*   **Goal:** Automate the qualitative review.
*   **Deliverable:** Deploy the RAG pipeline. Implement the automated "Brag Document" generator and PR sentiment analysis. 

### Milestone 4: Beta Testing & Calibration (Weeks 11-12)
*   **Goal:** Ensure the system doesn't produce dystopian results.
*   **Deliverable:** Run the system in "Shadow Mode" on a past performance review cycle. Compare the AI's recommendations with the actual human manager's decisions. Tune the prompts and weights based on the delta.

---

## 6. Success Metrics (How to know it worked)
1.  **Reduction in Review Time:** Managers spend 50% less time writing performance reviews because the AI generates the first draft of the dossier.
2.  **Retention of "Glue" Engineers:** The system successfully identifies and promotes at least 2 engineers per quarter who were previously overlooked because they focused on infrastructure/mentorship rather than flashy features.
3.  **Decreased PIP Appeals:** Performance Improvement Plans (PIPs) are backed by empirical, multi-vector data, reducing subjective disputes and HR friction.

---

## 7. References

*   **Project Internship Report:** [Kutty Koncepts Industry Internship Report](file:///home/abinav/Projects/Project%20Argus/Kutty_Koncepts_Internship_Report.md)