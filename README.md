# 🤖 AI Meeting Assistant

An intelligent meeting assistant that connects to your Microsoft Calendar, allowing you to manage your schedule through a simple chat interface over WhatsApp or a web UI. Powered by Google's Gemini AI.

## ✨ Features

- **Microsoft Calendar Integration**: Securely connects to your Microsoft 365 account.
- **Natural Language Understanding**: Ask about your schedule in plain English (e.g., "What's my next meeting?", "Am I free tomorrow at 2 PM?").
- **Meeting Scheduling**: Create new events with attendees by describing the meeting (e.g., "Schedule a team sync tomorrow at 10 AM with user@example.com").
- **WhatsApp & Web UI**: Interact with the assistant via WhatsApp messages or a user-friendly web interface.
- **Confirmation Flow**: Meetings are only scheduled after your explicit confirmation.

## 🏛️ Architecture

The application consists of three main services orchestrated by Docker Compose:

- **Backend**: A FastAPI application that handles:
    - Microsoft OAuth2 authentication.
    - A Twilio webhook for receiving WhatsApp messages.
    - Core logic for calendar integration and AI processing.
- **Frontend**: A Streamlit application providing a web-based chat interface.
- **Ngrok**: Exposes the local backend service to the internet, enabling callbacks from Microsoft and Twilio.

```
+-----------------+      +-----------------+      +----------------------+
|   WhatsApp User |----->|     Twilio      |----->|        Ngrok         |
+-----------------+      +-----------------+      +----------------------+
                                                         |
                                                         v
+-----------------+      +-------------------+      +----------------------+
| Web Browser User|----->| Streamlit Frontend|----->|    FastAPI Backend   |
+-----------------+      +-------------------+      +----------------------+
                                                         ^      |
                                                         |      v
                                          +------------------+  +----------------------+
                                          | Google Gemini AI |  | Microsoft Graph API  |
                                          +------------------+  +----------------------+
```

## 🚀 Getting Started

### Prerequisites

- [Docker](https://www.docker.com/get-started) and [Docker Compose](https://docs.docker.com/compose/install/)
- A Microsoft 365 account with administrative consent for the required permissions.
- A Google AI (Gemini) API Key.
- A Twilio account with a configured WhatsApp-enabled number.
- An Ngrok account and authtoken.

### Installation

1.  **Clone the repository:**
    ```bash
    git clone <your-repository-url>
    cd meeting-assistant
    ```

2.  **Configure Environment Variables:**
    Create a `.env` file in the project root by copying the example:
    ```bash
    cp .env.example .env
    ```
    Fill in the required values in the `.env` file. See the [Environment Variables](#-environment-variables) section for details.

3.  **Build and run the application:**
    ```bash
    docker-compose up --build
    ```
    This command will build the Docker images for the backend and frontend and start all services.

### Usage

- **Web Interface**: Navigate to `http://localhost:8501`. Log in with your Microsoft account to start chatting.
- **WhatsApp**:
    1. Send a message to your configured Twilio WhatsApp number.
    2. You will receive an authentication link. Open it and log in with your Microsoft account.
    3. You will be redirected back to WhatsApp, and your account will be linked.
    4. Start managing your calendar by sending messages.

## ⚙️ Environment Variables

The `.env` file is required to run the application.

| Variable                  | Description                                                                                                                             |
| ------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `MS_CLIENT_ID`            | **Required.** The Application (client) ID for your registered Microsoft Entra App.                                                      |
| `MS_CLIENT_SECRET`        | **Required.** The client secret for your Microsoft Entra App.                                                                           |
| `MS_TENANT_ID`            | **Required.** The Directory (tenant) ID of your Microsoft Entra App.                                                                    |
| `GEMINI_API_KEY`          | **Required.** Your API key for the Google Gemini service.                                                                               |
| `NGROK_AUTHTOKEN`         | **Required.** Your authtoken for the Ngrok service.                                                                                     |
| `NGROK_DOMAIN`            | **Required.** The custom domain you have configured in Ngrok (e.g., `your-unique-name.ngrok-free.app`).                                   |
| `PUBLIC_URL`              | **Required.** The full public URL provided by Ngrok (e.g., `https://your-unique-name.ngrok-free.app`).                                     |
| `TWILIO_ACCOUNT_SID`      | **Required.** Your Twilio Account SID.                                                                                                  |
| `TWILIO_AUTH_TOKEN`       | **Required.** Your Twilio Auth Token.                                                                                                   |
| `TWILIO_WHATSAPP_NUMBER`  | **Required.** Your Twilio WhatsApp phone number in the format `whatsapp:+14155238886`.                                                  |

### Microsoft App Registration Scopes

When setting up your app in Microsoft Entra ID, you need to grant the following delegated permissions for the Microsoft Graph API:
- `Calendars.ReadWrite`
- `User.Read`
- `offline_access`
- `openid`
- `profile`

Make sure to configure the Redirect URI to `https://<your-ngrok-domain>/auth/callback`.
