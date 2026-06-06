# Foresignal Workflow Diagram

End-to-end view of data flow, client engagement, and services across tiers.

## 1. Layered System Workflow

```mermaid
flowchart TB
    %% ============ CLIENT LAYER ============
    subgraph CLIENT["CLIENT LAYER (Browser :3000)"]
        direction LR
        UI_Dash["Dashboard"]
        UI_Sig["Signals & Receipts"]
        UI_Eng["Engagement Inbox"]
        UI_Intel["Intelligence"]
        UI_Play["Playbooks"]
        UI_Net["Network / Warm Paths"]
        UI_Set["Integrations & Settings"]
    end

    %% ============ EDGE / GATEWAY ============
    subgraph EDGE["EDGE LAYER (Vite + Reverse Proxy)"]
        direction LR
        ReactApp["React 18 + TS + Tailwind<br/>Zustand · TanStack Query"]
        AuthGate["Auth Gate · JWT / Google OAuth"]
    end

    %% ============ API LAYER ============
    subgraph API["API LAYER — FastAPI :8000  (/api/v1)"]
        direction LR
        Ep_Health["/health"]
        Ep_Intg["/integrations/status"]
        Ep_Intel["/intelligence/*"]
        Ep_Play["/playbooks"]
        Ep_Net["/network/overview"]
        Ep_Sig["/signals"]
        Ep_Eng["/engagement"]
    end

    %% ============ SERVICE LAYER ============
    subgraph SERVICES["DOMAIN SERVICE LAYER"]
        direction TB
        Svc_Auth["auth_service"]
        Svc_Sig["signal_service"]
        Svc_Score["scoring_service<br/>(ICP · Authority · Intent · Urgency · Revenue)"]
        Svc_Intel["intelligence_service"]
        Svc_Eng["engagement_service<br/>(guardrails · cite-the-post)"]
        Svc_Play["playbook_service"]
        Svc_Net["network_service"]
        Svc_CRM["crm_service"]
        Svc_Bill["billing_service"]
        Svc_Anly["analytics_service"]
    end

    %% ============ AGENT LAYER ============
    subgraph AGENTS["AI AGENT LAYER (LangGraph · Claude)"]
        direction LR
        Ag_Signal["signal_agent"]
        Ag_Research["research_agent"]
        Ag_Intent["intent_agent"]
        Ag_Strategy["strategy_agent"]
        Ag_Message["message_agent"]
        Ag_Learn["learning_agent"]
        Ag_Graph["graph.py<br/>(orchestrator)"]
    end

    %% ============ ASYNC / WORKERS ============
    subgraph WORKERS["ASYNC EXECUTION LAYER"]
        direction LR
        Celery_W["Celery Worker"]
        Celery_B["Celery Beat<br/>(periodic ingest · rescore · learn)"]
        Redis[("Redis 7<br/>broker · cache")]
    end

    %% ============ DATA LAYER ============
    subgraph DATA["DATA LAYER"]
        direction LR
        PG[("PostgreSQL 16 + pgvector<br/>signals · scores · intelligence<br/>engagements · playbooks · revenue")]
        Neo4j[("Neo4j<br/>warm-path graph")]
        Mem0[("Mem0<br/>long-term prospect memory")]
    end

    %% ============ EXTERNAL / INTEGRATIONS ============
    subgraph EXT["EXTERNAL INTEGRATION LAYER"]
        direction TB
        Reddit["Reddit API<br/>(community ingest)"]
        SendGrid["SendGrid<br/>(email send)"]
        GoogleOAuth["Google OAuth"]
        HubSpot["HubSpot / Salesforce<br/>(CRM sync)"]
        Calendly["Calendly<br/>(meetings + attribution)"]
        Apify["Apify (enrichment)"]
        Cohere["Cohere (rerank)"]
        Anthropic["Anthropic Claude API"]
        AzureAI["Azure OpenAI (optional)"]
        Temporal["Temporal<br/>(durable workflows)"]
        LangSmith["LangSmith (traces)"]
        Braintrust["Braintrust<br/>(pre-send eval gate)"]
    end

    %% ===== CLIENT ↔ EDGE ↔ API =====
    UI_Dash & UI_Sig & UI_Eng & UI_Intel & UI_Play & UI_Net & UI_Set --> ReactApp
    ReactApp --> AuthGate --> API

    %% ===== API ↔ SERVICES =====
    Ep_Sig --> Svc_Sig
    Ep_Intel --> Svc_Intel
    Ep_Play --> Svc_Play
    Ep_Net --> Svc_Net
    Ep_Eng --> Svc_Eng
    Ep_Intg --> Svc_Auth
    Ep_Health --> Svc_Anly

    %% ===== SERVICES ↔ AGENTS =====
    Svc_Sig --> Ag_Graph
    Svc_Intel --> Ag_Graph
    Svc_Eng --> Ag_Graph
    Ag_Graph --> Ag_Signal --> Ag_Research --> Ag_Intent --> Ag_Strategy --> Ag_Message
    Ag_Message --> Ag_Learn

    %% ===== SERVICES ↔ WORKERS =====
    Svc_Sig -.queue.-> Redis
    Svc_Score -.queue.-> Redis
    Svc_Eng -.queue.-> Redis
    Redis --> Celery_W
    Celery_B --> Redis
    Celery_W --> Ag_Graph
    Celery_W --> Svc_Score
    Celery_W --> Svc_Intel

    %% ===== SERVICES ↔ DATA =====
    Svc_Sig & Svc_Score & Svc_Intel & Svc_Eng & Svc_Play & Svc_Anly & Svc_Bill & Svc_CRM --> PG
    Svc_Net --> Neo4j
    Svc_Net --> Mem0

    %% ===== AGENTS / SERVICES ↔ EXTERNAL =====
    Celery_W --> Reddit
    Ag_Research --> Apify
    Ag_Research --> Cohere
    Ag_Intent --> Anthropic
    Ag_Message --> Anthropic
    Ag_Message --> AzureAI
    Ag_Message --> Braintrust
    Ag_Graph --> LangSmith
    Svc_Eng --> SendGrid
    Svc_Eng --> Temporal
    Svc_CRM --> HubSpot
    Svc_Auth --> GoogleOAuth
    Svc_Eng --> Calendly

    %% ===== STYLES =====
    classDef client fill:#FFE3D1,stroke:#FF6A3D,color:#3A1A0E;
    classDef edge fill:#FFD9B0,stroke:#FF8A4C,color:#3A1A0E;
    classDef api fill:#FFC080,stroke:#E85D2A,color:#3A1A0E;
    classDef svc fill:#FFE7A8,stroke:#C9921F,color:#3A1A0E;
    classDef agent fill:#E8DCFB,stroke:#6E4BD1,color:#1F1140;
    classDef worker fill:#D6F0FF,stroke:#1F7AB5,color:#0B2B40;
    classDef data fill:#CFE9D6,stroke:#2F8A4F,color:#0F2B17;
    classDef ext fill:#EDEDED,stroke:#777,color:#222;

    class UI_Dash,UI_Sig,UI_Eng,UI_Intel,UI_Play,UI_Net,UI_Set client;
    class ReactApp,AuthGate edge;
    class Ep_Health,Ep_Intg,Ep_Intel,Ep_Play,Ep_Net,Ep_Sig,Ep_Eng api;
    class Svc_Auth,Svc_Sig,Svc_Score,Svc_Intel,Svc_Eng,Svc_Play,Svc_Net,Svc_CRM,Svc_Bill,Svc_Anly svc;
    class Ag_Signal,Ag_Research,Ag_Intent,Ag_Strategy,Ag_Message,Ag_Learn,Ag_Graph agent;
    class Celery_W,Celery_B,Redis worker;
    class PG,Neo4j,Mem0 data;
    class Reddit,SendGrid,GoogleOAuth,HubSpot,Calendly,Apify,Cohere,Anthropic,AzureAI,Temporal,LangSmith,Braintrust ext;
```

## 2. Core Data-Flow Sequence (Signal → Revenue)

```mermaid
sequenceDiagram
    autonumber
    participant Comm as Public Community<br/>(Reddit)
    participant Beat as Celery Beat
    participant Worker as Celery Worker
    participant Graph as LangGraph Orchestrator
    participant LLM as Claude / Azure OpenAI
    participant Score as scoring_service
    participant DB as Postgres + pgvector
    participant API as FastAPI
    participant UI as React Inbox
    participant Rep as Sales Rep (Human)
    participant Email as SendGrid
    participant Cal as Calendly
    participant CRM as HubSpot / Salesforce

    Beat->>Worker: tick (ingest job)
    Worker->>Comm: pull new posts/threads
    Worker->>Graph: signal payload
    Graph->>LLM: research · intent · counter-signal
    LLM-->>Graph: classification + receipts
    Graph->>Score: features (ICP · authority · intent · urgency · revenue)
    Score->>DB: SignalScore + SignalIntelligence (explainability)
    Worker->>DB: persist receipts + citations
    API->>DB: query intelligence overview
    UI->>API: GET /api/v1/intelligence/*
    UI-->>Rep: render scored feed + source receipts
    Rep->>UI: approve / edit draft (cite-the-post)
    UI->>API: POST /engagement/send
    API->>Email: send guarded message
    Email-->>Comm: outreach lands in thread/DM
    Cal-->>API: webhook (meeting booked)
    API->>CRM: sync contact + activity
    CRM-->>API: deal outcome
    API->>DB: revenue attribution → originating signal
```

## 3. Client Engagement Loop (Human-in-the-loop)

```mermaid
flowchart LR
    A[Signal scored<br/>+ receipts] --> B{Guardrails<br/>pass?}
    B -- No --> S[Suppress / counter-signal]
    B -- Yes --> C[Reputation budget check]
    C --> D[Draft generated<br/>cite-the-post]
    D --> E{Braintrust<br/>eval gate}
    E -- Fail --> D
    E -- Pass --> F[Queued for human review]
    F --> G[Rep approves / edits]
    G --> H[Send via SendGrid<br/>or Temporal workflow]
    H --> I[Track reply / meeting<br/>Calendly · CRM]
    I --> J[Attribute revenue<br/>back to source post]
    J --> K[learning_agent updates<br/>ICP + scoring weights]
    K --> A

    classDef ok fill:#CFE9D6,stroke:#2F8A4F;
    classDef warn fill:#FFE7A8,stroke:#C9921F;
    classDef stop fill:#FFD0D0,stroke:#C0392B;
    class B,E warn
    class S stop
    class H,I,J,K ok
```

## Tier Summary

| Tier | Purpose | Services |
| --- | --- | --- |
| Client | Operator UX | React app · 7 authenticated surfaces |
| Edge | Auth + routing | Vite · JWT · Google OAuth |
| API | Contract surface | FastAPI `/api/v1/*` |
| Domain Services | Business logic | signal · scoring · intelligence · engagement · playbook · network · crm · billing · analytics · auth |
| AI Agents | Reasoning | LangGraph orchestrator → signal · research · intent · strategy · message · learning |
| Async | Throughput | Celery worker · beat · Redis broker |
| Data | Persistence | Postgres + pgvector · Neo4j · Mem0 |
| External | Capability gates | Reddit · SendGrid · HubSpot/Salesforce · Calendly · Apify · Cohere · Anthropic · Azure OpenAI · Temporal · LangSmith · Braintrust |
