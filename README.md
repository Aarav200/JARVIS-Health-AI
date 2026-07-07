<div align="center">

# 🤖 JARVIS Health AI

### *A Multi-Agent AI-Powered Hospital Management Platform*

```
       ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗
       ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝
       ██║███████║██████╔╝██║   ██║██║███████╗
  ██   ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║
  ╚█████╔╝██║  ██║██║  ██║ ╚████╔╝ ██║███████║
   ╚════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝
            H E A L T H   A I
```

**Distributed Multi-Agent Architecture for Modern Hospital Operations**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-High%20Performance-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![HTML5](https://img.shields.io/badge/HTML5-Markup-E34F26?style=for-the-badge&logo=html5&logoColor=white)](https://developer.mozilla.org/en-US/docs/Web/HTML)
[![CSS3](https://img.shields.io/badge/CSS3-Styling-1572B6?style=for-the-badge&logo=css3&logoColor=white)](https://developer.mozilla.org/en-US/docs/Web/CSS)
[![JavaScript](https://img.shields.io/badge/JavaScript-Interactivity-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)

</div>

---

## 📖 Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Architecture](#-architecture)
- [Agent Responsibilities](#-agent-responsibilities)
- [Voice Assistant](#-voice-assistant-jarvis)
- [Admin Dashboard](#-admin-dashboard)
- [CRUD Operations](#-crud-operations)
- [REST APIs](#-rest-apis)
- [Database](#-database)
- [Technology Stack](#-technology-stack)
- [Repository Structure](#-repository-structure)
- [Installation Guide](#-installation-guide)
- [Running Locally](#-running-locally)
- [Screenshots](#-screenshots)
- [API Overview](#-api-overview)
- [Roadmap](#-roadmap)
- [Contributing](#-contributing)
- [License](#-license)
- [Acknowledgements](#-acknowledgements)

---

## 🏥 Overview

**JARVIS Health AI** is a distributed, multi-agent, AI-powered hospital management platform built with **FastAPI**, **Python**, **HTML**, **CSS**, and **JavaScript**.

Instead of relying on a single monolithic backend, JARVIS Health AI is designed around a **distributed agent architecture**, where a central **Manager Agent** orchestrates a network of specialized agents — each responsible for a distinct domain of hospital operations (patient data, computer vision, communication, analytics, and camera monitoring).

This architecture mirrors how real hospitals operate — multiple departments working independently, but coordinated through a central authority — making the system modular, scalable, and easy to extend with new agents in the future.

At its core, JARVIS Health AI aims to bring together:

- 🧠 Intelligent task routing between agents
- 🎙️ A voice-controlled assistant ("Jarvis") for hands-free operations
- 🖥️ A real-time, cyberpunk-themed admin dashboard
- 🏨 Full hospital operations management (patients, doctors, beds, medicines, queues)
- 📊 Live monitoring of every agent in the system

> **Note:** This README documents only the components and technologies that currently exist in the Version 1 codebase. No speculative or unimplemented technology is referenced.

---

## ✨ Features

| | Feature | Description |
|---|---|---|
| 🎙️ | **Voice Assistant ("Jarvis")** | Hands-free voice-driven control over hospital operations |
| 🖥️ | **Admin Dashboard** | Centralized control panel for managing the entire hospital system |
| 💊 | **Medicine Inventory Management** | Track, add, update, and monitor medicine stock levels |
| 🩺 | **Doctor Management** | Manage doctor profiles, availability, and assignments |
| 🛏️ | **Bed Management** | Real-time tracking of bed occupancy and availability |
| 🧑‍⚕️ | **Patient Management** | Register, update, and monitor patient records |
| ⏳ | **Queue Management** | Manage and streamline patient queues |
| 📊 | **Hospital Dashboard** | Real-time overview of hospital-wide metrics |
| 🔴 | **Live Agent Monitoring** | Track health and status of every agent in real time |
| 🔀 | **Multi-Agent Task Routing** | Manager Agent intelligently routes tasks to the correct agent |
| 💓 | **Health Monitoring** | System-wide health checks across all agents |
| 🔌 | **REST APIs** | Well-defined REST endpoints across all agents |
| 🗃️ | **CRUD Operations** | Full Create, Read, Update, Delete support across modules |
| 🗄️ | **SQLite Database** | Lightweight, file-based persistent storage |
| ⚡ | **Real-Time Dashboard** | Live-updating UI reflecting current hospital state |
| 🌆 | **Cyberpunk UI** | A visually striking, neon-inspired user interface |

---

## 🏗️ Architecture

JARVIS Health AI follows a **hub-and-spoke multi-agent architecture**. The **Manager Agent** acts as the central orchestrator, receiving requests from the user layer and routing them to the appropriate specialized agent. Each agent operates independently and communicates back through the Manager Agent, with the **SQLite Database** serving as the shared persistence layer.

```mermaid
flowchart TD
    U["👤 User<br/>(Voice / Dashboard / Web UI)"]

    MA["🧠 Manager Agent<br/>Central Orchestrator & Task Router"]

    OA["⚙️ Operations Agent<br/>Patients • Doctors • Beds • Queues • Medicine"]
    VA["👁️ Vision Agent<br/>Image / Visual Processing"]
    CA["📡 Communication + Analytics Agent<br/>Messaging, Reporting & Analytics"]
    CM["🎥 Camera Module<br/>Live Camera Feed & Monitoring"]

    DB[("🗄️ SQLite Database")]

    U -->|"Voice Commands / HTTP Requests"| MA
    MA -->|"Routes Hospital Ops Tasks"| OA
    MA -->|"Routes Vision Tasks"| VA
    MA -->|"Routes Communication/Analytics Tasks"| CA
    MA -->|"Routes Camera Tasks"| CM

    OA -->|"Read / Write"| DB
    VA -->|"Read / Write"| DB
    CA -->|"Read / Write"| DB
    CM -->|"Read / Write"| DB

    OA -.->|"Response"| MA
    VA -.->|"Response"| MA
    CA -.->|"Response"| MA
    CM -.->|"Response"| MA

    MA -.->|"Aggregated Response"| U
```

### Component Explanation

| Component | Role in the System |
|---|---|
| **User** | Interacts with the system through the Admin Dashboard, Hospital Dashboard, or the Voice Assistant. |
| **Manager Agent** | The central brain of the system. Receives every incoming request, determines intent, and routes it to the correct downstream agent. Aggregates responses before returning them to the user. |
| **Operations Agent** | Handles all core hospital operations — patients, doctors, beds, queues, and medicine inventory. |
| **Vision Agent** | Handles image and visual-data processing tasks routed to it by the Manager Agent. |
| **Communication + Analytics Agent** | Handles messaging/communication workflows and generates analytical insights from hospital data. |
| **Camera Module** | Interfaces with camera hardware/feeds for live monitoring, coordinated by the Manager Agent. |
| **SQLite Database** | The shared, lightweight persistence layer used by all agents to store and retrieve hospital data. |

---

## 🧩 Agent Responsibilities

### 🧠 Manager Agent
The Manager Agent is the **central orchestrator** of the entire platform. Its responsibilities include:
- Receiving all incoming requests from the user interface and voice assistant.
- Determining which specialized agent should handle a given task.
- Routing tasks to the **Operations**, **Vision**, and **Communication + Analytics** agents.
- Aggregating and returning responses back to the user.
- Monitoring the health and availability of all connected agents.

### 👁️ Vision Agent
The Vision Agent is responsible for **visual/image-based processing** within the platform:
- Processing visual data routed to it by the Manager Agent.
- Exposing its capabilities through its own REST API.
- Reporting its health/status back to the Manager Agent for live monitoring.

### ⚙️ Operations Agent
The Operations Agent is the backbone of **day-to-day hospital operations**:
- Patient Management — registering and updating patient records.
- Doctor Management — managing doctor profiles and assignments.
- Bed Management — tracking bed availability and occupancy.
- Queue Management — managing patient queues.
- Medicine Inventory Management — tracking medicine stock and updates.
- Performing full CRUD operations against the SQLite database for all of the above.

### 📡 Communication + Analytics Agent
This agent combines two closely related responsibilities:
- **Communication** — handling messaging and notification-related workflows within the system.
- **Analytics** — generating insights and analytical data from hospital records to support the dashboards.

### 🎥 Camera Module
The Camera Module manages **live camera-based monitoring**:
- Interfacing with camera feeds for real-time monitoring.
- Relaying visual/monitoring data through the Manager Agent when required.

---

## 🎙️ Voice Assistant ("Jarvis")

The **Jarvis Voice Assistant** provides a hands-free interface into the platform. Users can issue voice commands that are captured by the frontend, sent to the **Manager Agent**, and routed to the appropriate agent for execution — enabling voice-driven control over hospital operations without needing to manually navigate the dashboard.

## 🖥️ Admin Dashboard

The **Admin Dashboard** is the central web-based control panel of JARVIS Health AI. Built with HTML, CSS, and JavaScript, it provides:
- A real-time view of hospital-wide metrics.
- Live status/health monitoring of every agent.
- Interfaces for managing patients, doctors, beds, medicine inventory, and queues.
- A cyberpunk-inspired visual theme for an engaging user experience.

## 🗃️ CRUD Operations

Every core hospital entity — **patients, doctors, beds, medicine inventory, and queues** — supports full **Create, Read, Update, and Delete (CRUD)** operations through the Operations Agent's REST API, backed by the SQLite database.

## 🔌 REST APIs

Each agent in the system (Manager, Operations, Vision, Communication + Analytics, and the Camera Module) exposes its own set of **REST API endpoints**, built with **FastAPI**. This allows each agent to be developed, tested, and run independently, while still being orchestrated as a unified system through the Manager Agent.

## 🗄️ Database

JARVIS Health AI uses **SQLite** as its persistence layer:
- A lightweight, file-based, zero-configuration database.
- Shared across agents for storing hospital data — patients, doctors, beds, medicine inventory, and queue records.
- Accessed by agents through their respective FastAPI services.

---

## 🛠️ Technology Stack

| Layer | Technology |
|---|---|
| **Backend Framework** | FastAPI (Python) |
| **Language** | Python |
| **Database** | SQLite |
| **Frontend** | HTML, CSS, JavaScript |
| **API Style** | REST |
| **UI Theme** | Cyberpunk-inspired custom design |
| **Server** | Uvicorn (ASGI) |

---

## 📁 Repository Structure

```
jarvis-health-ai/
│
├── manager-agent/
│   └── manager-agent/
│       ├── app/
│       │   └── main.py
│       └── requirements.txt
│
├── operations-agent/
│   └── operations-agent/
│       ├── app/
│       │   └── main.py
│       └── requirements.txt
│
├── vision-agent/
│   └── vision-agent/
│       ├── app/
│       │   └── main.py
│       └── requirements.txt
│
├── communication-analytics-agent/
│   └── communication-analytics-agent/
│       ├── app/
│       │   └── main.py
│       └── requirements.txt
│
├── camera-module/
│   └── camera-module/
│       ├── app/
│       │   └── main.py
│       └── requirements.txt
│
├── frontend/
│   ├── index.html
│   ├── css/
│   └── js/
│
├── .gitignore
├── LICENSE
└── README.md
```

> 📌 Folder names above reflect the current project layout used by each independently runnable agent service.

---

## ⚙️ Installation Guide

### Prerequisites

- **Python 3.10+**
- **pip** (Python package manager)
- A modern web browser (for the Admin Dashboard / Hospital Dashboard)

### Clone the Repository

```bash
git clone https://github.com/<your-username>/jarvis-health-ai.git
cd jarvis-health-ai
```

Each agent is an independently runnable FastAPI service with its own virtual environment and dependencies. Follow the [Running Locally](#-running-locally) section below to start each one.

---

## ▶️ Running Locally

> 💡 **Tip:** Each agent runs as its own independent FastAPI service on its own port. Start each service in a separate terminal window.

### 1️⃣ Manager Agent

```bash
cd manager-agent/manager-agent
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2️⃣ Vision Agent

```bash
cd vision-agent/vision-agent
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

### 3️⃣ Operations Agent

```bash
cd operations-agent/operations-agent
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8002
```

### 4️⃣ Communication + Analytics Agent

```bash
cd communication-analytics-agent/communication-analytics-agent
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8003
```

### 5️⃣ Camera Module

```bash
cd camera-module/camera-module
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8004
```

> ⚠️ **macOS/Linux users:** Replace `venv\Scripts\activate` with `source venv/bin/activate`.

Once all agents are running, open the frontend (Admin Dashboard) in your browser to interact with the fully orchestrated system.

---

## 🖼️ Screenshots

## Dashboard
(Add screenshot here)

## Voice Assistant
(Add screenshot here)

## Admin Dashboard
(Add screenshot here)

## Medicine Inventory
(Add screenshot here)

---

## 📡 API Overview

> Each agent independently exposes its own REST API via FastAPI. Below is a high-level summary of the API surface currently provided by the platform.

| Agent | Base Responsibility | Example Endpoint Categories |
|---|---|---|
| **Manager Agent** | Task routing & orchestration | Health checks, task routing endpoints |
| **Operations Agent** | Hospital operations | Patients, Doctors, Beds, Queues, Medicine Inventory (CRUD) |
| **Vision Agent** | Visual data processing | Vision-processing endpoints |
| **Communication + Analytics Agent** | Messaging & analytics | Communication endpoints, analytics/report endpoints |
| **Camera Module** | Camera feed monitoring | Camera status & monitoring endpoints |

> 📘 Interactive API documentation is available for each running agent via FastAPI's built-in Swagger UI at `/docs` (e.g. `http://localhost:8000/docs` for the Manager Agent).

---

## 🗺️ Roadmap

- [ ] Expand automated test coverage across all agents
- [ ] Add authentication & role-based access control
- [ ] Containerize each agent with Docker
- [ ] Add centralized logging across agents
- [ ] Migrate to a production-grade database option
- [ ] Enhance the Vision Agent's capabilities
- [ ] Expand analytics and reporting features

## 🚀 Future Features

- Mobile-friendly dashboard views
- Notification system integration
- Additional specialized agents as hospital needs grow
- Enhanced voice command coverage for Jarvis

---

## 🤝 Contributing

Contributions are welcome and appreciated! To contribute:

1. **Fork** the repository
2. **Create** a new branch (`git checkout -b feature/your-feature-name`)
3. **Commit** your changes (`git commit -m "Add your feature"`)
4. **Push** to your branch (`git push origin feature/your-feature-name`)
5. **Open** a Pull Request

Please ensure your code follows the existing project structure and style before submitting a PR.

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgements

- [FastAPI](https://fastapi.tiangolo.com/) — for powering the backend services of every agent
- [SQLite](https://www.sqlite.org/) — for lightweight, reliable data persistence
- [Uvicorn](https://www.uvicorn.org/) — for serving the FastAPI applications
- The open-source community for tools and inspiration that shaped this project's design

---

<div align="center">

**Made with ❤️ and a lot of coffee.**

*JARVIS Health AI — Bringing intelligent, multi-agent automation to hospital management.*

</div>
