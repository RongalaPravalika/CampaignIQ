
# 📊 CampaignIQ

### AI-Powered Marketing Campaign Intelligence Platform

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Gemini](https://img.shields.io/badge/Google-Gemini-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-Computer%20Vision-green)

## 📌 Project Overview

CampaignIQ is an AI-powered marketing intelligence
platform that analyzes advertising campaigns,
evaluates performance, and recommends optimized
budget allocations.

The system combines Generative AI, computer vision,
database retrieval, mathematical optimization,
and automated decision validation.

Developed for HackerRank Orchestrate Hackathon 2026.

## 🚀 Key Features

- AI-powered marketing campaign analysis
- Intelligent advertising budget optimization
- Image and video frame analysis
- Automated performance calculations
- A/B testing and comparison analysis
- Creative improvement recommendations
- Evidence-based decision making
- Automated response validation
- Parallel request processing
- Interactive analytics dashboard

## 📊 Project Results

| Performance Metric | Result |
|---|---:|
| Marketing Requests Processed | 500 |
| Campaigns Analyzed | 30 |
| Local Evaluation Passed | 500 |
| Local Evaluation Failed | 0 |
| Local Evaluation Pass Rate | 100% |
| Recorded AI Tokens | 7,237,550 |

These results are based on the project's custom
local evaluator, not the official HackerRank score.

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Marketing Request] --> B[SQLite Data Retrieval]
    B --> C[Performance Analysis]
    B --> D[Image and Video Analysis]
    C --> E[Budget Optimization]
    D --> E
    E --> F[Google Gemini AI Agent]
    F --> G[Decision Correction]
    G --> H[Automated Evaluation]
    H --> I[Structured CSV Output]
    I --> J[Streamlit Dashboard]
```

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend development |
| Google Gemini | AI reasoning |
| SQLite | Database retrieval |
| OpenCV | Video frame analysis |
| Pillow | Image processing |
| Pandas | Data analysis |
| NumPy | Numerical calculations |
| Streamlit | Dashboard development |
| Plotly | Interactive visualizations |

## 📂 Project Structure

```text
CampaignIQ/
├── .streamlit/
│   └── config.toml
├── code/
│   ├── agent.py
│   ├── dashboard.py
│   ├── data_loader.py
│   ├── performance.py
│   ├── creative_analyzer.py
│   ├── budget_optimizer.py
│   ├── booking_optimizer.py
│   ├── bundle_optimizer.py
│   ├── decision_corrector.py
│   ├── evaluator.py
│   ├── prompts.py
│   ├── main.py
│   ├── fast_main.py
│   └── requirements.txt
├── .gitignore
└── README.md
```

## 💻 Installation

Clone the repository:

```bash
git clone https://github.com/RongalaPravalika/CampaignIQ.git
cd CampaignIQ
```

Install dependencies:

```bash
pip install -r code/requirements.txt
```

For AI agent execution, configure your own Gemini
API key in a local .env file.

Never commit API keys to GitHub.

## 📈 Running the Dashboard

```bash
python -m streamlit run code/dashboard.py
```

Open http://localhost:8501 in your browser.

The original hackathon dataset and generated
results are not included in this repository.
Authorized input data and output files are
required to run the existing dashboard.

## 🔮 Future Scope

- Real-time marketing campaign monitoring
- Google Ads and Meta Ads integration
- Predictive marketing analytics
- Live AI recommendations
- Automated marketing reports
- Cloud-based dashboard deployment

## 👩‍💻 Developer

**Pravalika Rongala**

Shri Vishnu Engineering College for Women

Computer Science and Engineering
(Artificial Intelligence & Data Science)

GitHub: https://github.com/RongalaPravalika

## 🏆 Hackathon

HackerRank Orchestrate Hackathon 2026

---

Developed by Pravalika Rongala
