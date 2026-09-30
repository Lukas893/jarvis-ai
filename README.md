<div align="center">
  <h1>⚡ J.A.R.V.I.S. // STARK CORE HUD</h1>
  <p><b>Assistente de Inteligência Artificial Local • HUD Holográfico Cinematográfico • Síntese de Voz Neural</b></p>

  <p>
    <img src="https://img.shields.io/badge/Status-Operacional-00d4ff?style=for-the-badge&logo=shield" alt="Status">
    <img src="https://img.shields.io/badge/Cérebro-Ollama%20Local-7b2cbf?style=for-the-badge&logo=ollama" alt="Ollama">
    <img src="https://img.shields.io/badge/Voz-Edge--TTS%20Neural-00d4ff?style=for-the-badge" alt="Edge-TTS">
    <img src="https://img.shields.io/badge/Localização-Anápolis%20--%20GO-blue?style=for-the-badge" alt="Localização">
  </p>
</div>

---

## 🌌 Visão Geral

O **J.A.R.V.I.S.** é um sistema autônomo de inteligência artificial pessoal projetado para rodar localmente no seu computador. Inspirado na interface das armaduras de Tony Stark, ele combina um **HUD holográfico 3D reativo a áudio**, um **cérebro neural local** (sem custos de API para raciocínio) e uma **rotina matinal executiva** que organiza tarefas, agenda e clima.

---

## 🎯 Funcionalidades Principais

### 1. 🖥️ HUD Cinematográfico (Stark Core)
* **Palco Tático em 3 Colunas:** Visão ultrawide com telemetria de hardware (Ryzen/Radeon), monitoramento de rede e vitais.
* **Orbe 3D Reativo:** Anel holográfico em Three.js com ondas senoidais que deformam e pulsam no ritmo da voz do Jarvis.
* **Scanner Facial & Câmera:** Retículo com miras holográficas e linha de varredura ativa.
* **Cards Dinâmicos:** Notificações em *glassmorphism* que deslizam na tela trazendo dados em tempo real:
  * 🌤️ **Clima Local:** Previsão, umidade e temperatura de Anápolis - GO.
  * 📅 **Google Agenda:** Compromissos e reuniões do dia.
  * ⚡ **Tarefas & E-mails:** Pendências prioritárias do Google Tasks e Gmail.
  * 🌐 **Radar de Notícias:** Destaques tecnológicos e do mundo.

### 2. 🧠 Cérebro Local & Raciocínio (Ollama)
* Execução de modelos de linguagem diretamente no hardware local (`qwen2.5:7b` / `llama3.1`), garantindo privacidade absoluta e zero latência de rede externa.
* Respostas em streaming contínuo com transcrição via **Groq Whisper** (`large-v3-turbo`) para comandos por voz.

### 3. 🔊 Voz Neural de Alta Fidelidade (Edge-TTS)
* Síntese com a voz `pt-BR-AntonioNeural` modulada (`pitch="-3Hz"`, `rate="-4%"`), garantindo um tom grave, maduro e pausado.
* Persona configurada com etiqueta e polidez executiva (`senhor`).

### 4. 👏 Gatilho Acústico por Palmas (`clap_listen.py`)
* Detecção de palmas duplas em tempo real no microfone via `sounddevice`.
* Rotina de inicialização automática: abre o ambiente de desenvolvimento, navegadores e toca a saudação de boas-vindas do Jarvis.

---

## 🛠️ Arquitetura do Sistema

```text
├── configs/
│   └── openjarvis/
│       └── config.toml          # Configuração do motor, fuso de Brasília e voz
├── prompts/
│   └── personas/
│       └── jarvis.md            # Regras de fala, tom e persona do assistente
├── hud/
│   ├── index.html               # Estrutura do HUD e cards dinâmicos
│   ├── css/
│   │   └── style.css            # Estilização holográfica, néon e glassmorphism
│   └── js/
│       ├── orb_3d.js            # Renderização 3D WebGL do anel de ondas
│       └── app.js               # Conexão WebSocket e controle dos cards
├── scripts/
│   ├── oauth_all.py             # Autenticação OAuth (Google Agenda, Gmail, Spotify)
│   └── install/                 # Scripts de ambiente e compilação
├── clap_listen.py               # Detector de palmas duplas no microfone
├── run_hud.py                   # Servidor do HUD e API de comunicação
└── pyproject.toml               # Dependências do projeto