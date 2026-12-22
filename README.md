# 👶 Maison Enfant ERP (`kids_garments_erp_pro`)

A full-stack **Retail ERP & Inventory Management** web application built with **Python**, **Streamlit**, and **Supabase (PostgreSQL + Storage)** for a kids' garments store.

Designed for fast day-to-day store operations—combining relational database persistence, cloud-hosted product image storage, and an intuitive Streamlit interface.

**🔗 Repository:** `https://github.com/ramsha410410-arch/maison-enfant-erp`  
**🚀 Live Demo:** `https://YOUR-STREAMLIT-APP-URL.streamlit.app` *(If sleeping after inactivity, click the wake-up button and wait ~30 seconds.)*

---

## ✨ Key Features

- **Cloud Relational Database (Supabase PostgreSQL):** Persistent storage for products, inventory, and store transactions.
- **Product Image Storage (Supabase Storage):** Direct upload and cloud hosting for garment product photos.
- **Streamlit Web Interface:** Clean, responsive dashboard for managing catalog items and daily store workflows.
- **Production-Ready Secrets Configuration:** Secure credential management via `.streamlit/secrets.toml` (gitignored).

---

## 🏗️ Architecture

| Layer | Technology |
| :--- | :--- |
| **Frontend / App** | Python, Streamlit |
| **Database** | Supabase PostgreSQL |
| **Image Storage** | Supabase Storage |
| **Hosting** | Streamlit Community Cloud |

---

## 🚀 Running Locally

1. **Clone the repository**
   ```bash
   git clone [https://github.com/ramsha410410-arch/maison-enfant-erp.git](https://github.com/ramsha410410-arch/maison-enfant-erp.git)
   cd maison-enfant-erp
Create a virtual environment & install dependencies

Bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
Configure Secrets
Create .streamlit/secrets.toml with your Supabase credentials:

Ini, TOML
DATABASE_URL = "your-supabase-postgresql-url"
SUPABASE_URL = "your-supabase-project-url"
SUPABASE_KEY = "your-supabase-api-key"
Run the app

Bash
streamlit run app.py
Opens automatically at http://localhost:8501.

☁️ Deploying to Streamlit Community Cloud
Go to share.streamlit.io and connect ramsha410410-arch/maison-enfant-erp.

Add your DATABASE_URL, SUPABASE_URL, and SUPABASE_KEY in App Settings → Secrets.

Click Deploy.

🧰 Tech Stack
Language: Python

Framework: Streamlit

Database & Storage: Supabase (PostgreSQL + Storage)

Deployment: Streamlit Community Cloud, Git & GitHub

👩‍💻 Author
Rimsha Ahmad

Software Engineer | AI/ML & Full-Stack Developer

GitHub: @ramsha410410-arch

LinkedIn: Rimsha Ahmad
