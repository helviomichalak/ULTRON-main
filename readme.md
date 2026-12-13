# Sahrah

**Sahrah** é um fork do [ULTRON](https://github.com/ProjectJarvisTech/ULTRON-main): a mesma assistente de voz para Windows, com outro nome, um rosto humano realista, suporte a Claude e DeepSeek e um executável próprio (`Sahrah.exe`).

## O que mudou em relação ao ULTRON original

### Modelos de IA
- **Claude (Anthropic) nativo**: conector novo `providers/llm_anthropic.py`, falando direto com a API de mensagens da Anthropic, com streaming, imagens e chamada de ferramentas. Aparece como "Anthropic Claude" em ⚙ → ENGINE & PROVIDERS.
- **DeepSeek funcionando com ferramentas**: o modo de raciocínio do DeepSeek é desligado e o campo `reasoning_content` é enviado nas mensagens anteriores, o que corrige o erro 400 "The reasoning_content in the thinking mode must be passed back".
- **Sem Gemini**: com a chave do Gemini em branco, a Sahrah roda só com DeepSeek ou Claude para pensar, Whisper para ouvir e a voz do Windows ou da ElevenLabs para falar.

### Voz
- **Whisper aceita nomes de idioma**: "English", "Português" e "pt-BR" viram os códigos que a Whisper espera, e um idioma desconhecido passa a ser detectado sozinho em vez de quebrar.
- **Botão INSTALL da Whisper local**: o painel agora oferece instalar o `faster-whisper` quando ele falta. Antes, o botão não aparecia.
- **`Iniciar ULTRON.bat`**: abre o app com um duplo clique e instala o `faster-whisper` na primeira vez, se faltar.

### Avatar humano
- **Novo estilo de tela "HUMAN AVATAR"** (`gui/human_avatar.py`): troca a cabeça holográfica por um rosto realista. Um vídeo parado em loop toca enquanto ela ouve, e vídeos falando tocam enquanto ela fala, com transição suave. A foto aparece já ao abrir, e a cabeça holográfica só volta se o avatar falhar.
- **Ferramentas em `avatar/`**: `Testar avatar.bat` mede a placa de vídeo, e `Gerar clipes.bat` cria os vídeos a partir de uma foto com o modelo [talkinghead](https://github.com/Ampixa/talkinghead) (Apache-2.0), pelo DirectML, num ambiente separado.
- **Por que vídeos pré-gerados**: numa GTX 1080 Ti o modelo é cerca de 3 vezes mais lento que a fala, então os vídeos são gerados uma vez só. A boca se mexe como numa fala real, mas não forma as palavras exatas.

### Integração com o Claude
- **Plugin `claude_code`**: por voz ("pede pro Claude Code corrigir o site no projeto hm-site"), roda o Claude Code em segundo plano dentro de uma pasta de projeto e fala o resultado. Continua a mesma conversa por projeto, e a permissão é configurável (`acceptEdits`, `plan` etc.).
- **Plugin `claude_chat`**: manda mensagens para o app do Claude aberto no PC ("manda pro Claude...") e lê a última resposta na tela ("o que o Claude respondeu?"). As mensagens chegam marcadas com `[via ULTRON]`.

### App para Windows
- **`Sahrah.spec` + `Compilar Sahrah.bat`**: geram `dist\Sahrah\Sahrah.exe`, que roda sem Python instalado, e `Sahrah-diagnostico.exe`, que mostra os erros num console. A compilação também cria os atalhos "Sahrah" na Área de Trabalho e no Menu Iniciar, com ícone próprio (`config/sahrah.ico`).
- **Nome da assistente na tela**: o título da interface usa o nome configurado ("SAHRAH // NEURAL INTERFACE"), e o botão HUD alterna entre rosto animado, humano e reator.

## O que não está no repositório
- **Chaves de API**: o `config/api_keys.json` do repositório está vazio. As chaves ficam só no seu PC.
- **Foto e vídeos do avatar** (`avatar/rosto_*.png`, `avatar/clips/`): são gerados localmente e ignorados pelo git.
- **Saída da compilação** (`build/`, `dist/`).

## Instalação rápida (Windows)
```powershell
git clone https://github.com/helviomichalak/ULTRON-main.git
cd ULTRON-main
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe setup.py
```
Depois:
1. Dê duplo clique em `Iniciar ULTRON.bat`.
2. Em ⚙ → ENGINE & PROVIDERS → MY OWN SETUP, configure o THINKING com DeepSeek ou Claude.
3. Em CUSTOMISE ASSISTANT, mude o nome para Sahrah.
4. Para o avatar, rode `avatar\Testar avatar.bat` e depois `avatar\Gerar clipes.bat`.
5. Para o executável, rode `Compilar Sahrah.bat`.

---

# ⚡ ULTRON — Advanced Personal AI & Autonomous Intelligence System

### Beyond Voice Assistants. Beyond Automation. A New Level of Human–Computer Interaction.

**ULTRON** is an advanced, cross-platform personal AI assistant engineered to transform the way humans interact with computers. Combining real-time conversational intelligence, autonomous AI agents, visual perception, persistent memory, deep research, and system-level automation, ULTRON brings multiple dimensions of artificial intelligence together in one unified environment.

Designed around a modular architecture, ULTRON integrates powerful cloud-based AI models with locally hosted intelligence engines, allowing users to choose how their assistant thinks, listens, speaks, and operates.

Powered by Google's Gemini Live API and supporting multiple AI providers, ULTRON is designed to operate as more than a conventional chatbot. It can understand natural language, interact with the desktop, analyze visual information, process documents, conduct research, execute complex tasks, and maintain contextual awareness across sessions.

Its objective is simple:

**Create an intelligent digital system that doesn't just respond to commands, but actively helps users accomplish things.**

---

# 🧠 Core Intelligence

ULTRON combines several AI subsystems into a single conversational interface.

### Real-Time Conversational Intelligence
- Natural, low-latency voice conversations powered by Gemini Live.
- Real-time audio streaming and speech interaction.
- Context-aware responses that adapt to ongoing conversations.
- Multilingual communication with automatic language adaptation.
- Hybrid voice and keyboard interaction.
- Multiple selectable AI voices.
- ElevenLabs and alternative speech synthesis options.
- Local speech recognition and neural voice synthesis.
- Session continuity and extended conversations through context management.

### Multiple AI Engines & Model Providers

ULTRON is not restricted to a single AI provider.

Users can configure their preferred intelligence engine, including:

- Google Gemini Live.
- OpenAI-compatible APIs.
- Ollama.
- LM Studio.
- llama.cpp.
- vLLM.
- Groq.
- DeepSeek.
- Mistral.
- xAI.
- OpenRouter.
- Together AI.

The modular provider architecture allows users to configure speech recognition, language models, and speech synthesis independently.

This enables different configurations, from fully cloud-powered conversations to locally hosted AI pipelines.

### Persistent Memory & Contextual Awareness
- Remembers previous conversations and relevant personal context.
- Maintains project information and user preferences.
- Recalls information from earlier sessions.
- Session summaries and conversational continuity.
- Searchable long-term memory.
- Memory inspection and management through the interface.
- Context-aware responses based on stored information.

ULTRON is designed to maintain continuity rather than treating every conversation as an isolated interaction.

---

# 🤖 Autonomous Intelligence & Agent System

One of ULTRON's central capabilities is its ability to perform tasks beyond ordinary conversational responses.

### Autonomous Task Execution
- Breaks complex requests into multiple steps.
- Plans and executes supported actions.
- Uses available tools to accomplish objectives.
- Processes tool results and determines subsequent actions.
- Supports long-running background tasks.
- Allows users to monitor, redirect, or stop ongoing work.

### Background Agents
ULTRON can execute tasks independently of the active conversation.

Examples include:
- Conducting research for several minutes.
- Comparing products, technologies, and services.
- Investigating technical topics.
- Preparing structured reports.
- Processing information from multiple sources.
- Scheduling future research tasks.

Background tasks support checkpoints, allowing interrupted work to resume after application restarts.

### Deep Research Engine

ULTRON includes a structured research workflow:

1. **PLAN** — Identify research questions and objectives.
2. **INVESTIGATE** — Collect information from relevant sources.
3. **REVIEW** — Identify missing information and investigate further.
4. **WRITE** — Generate a structured report.
5. **VERIFY** — Check claims against collected source material.

Research reports can include citations, findings, confidence assessments, and supporting sources.

### Custom Agent Architecture
- Agents defined through Markdown configuration files.
- Individual agent instructions and tool permissions.
- Configurable execution budgets.
- Extensible agent architecture.
- Dedicated research and general-purpose agents.

---

# 🖥️ Advanced Desktop & System Automation

ULTRON integrates with the operating system to perform practical computer operations through natural-language commands.

### Desktop Control
- Launch desktop applications.
- Close applications by name.
- Manage application windows.
- Bring existing applications to the foreground.
- Execute keyboard shortcuts.
- Control mouse interactions.
- Type text and interact with desktop interfaces.
- Navigate and manage the desktop environment.

### System Management
- Adjust system volume.
- Control display brightness.
- Manage Wi-Fi settings.
- Execute system shortcuts.
- Access power-management operations.
- Monitor running applications.
- Perform supported shutdown and restart operations with user confirmation.

### Browser Automation
- Open websites and URLs.
- Navigate browser tabs.
- Interact with browser environments.
- Search and retrieve online information.
- Perform supported browser operations through natural language.

### File Intelligence
- Read and analyze local files.
- Summarize documents.
- Extract relevant information.
- Answer questions about document contents.
- Process information from supported file formats.

### Clipboard Intelligence
ULTRON can recognize copied text and provide contextual operations such as:

- Translation.
- Summarization.
- Explanation.
- Text correction.

---

# 👁️ Visual Intelligence & Perception

ULTRON extends beyond audio-based interaction through visual input.

### Screen Awareness
- Capture and analyze screen content.
- Understand visible application interfaces.
- Interpret visual information.
- Answer questions about displayed content.
- Use screen context during conversations.

### Webcam Integration
- Access supported webcam input.
- Process visual information through compatible vision models.
- Combine visual input with conversational context.

### Dynamic Content Interface
ULTRON can display information directly inside its HUD, including:

- Web search results.
- News.
- Research findings.
- Video content.
- Images.
- Structured information.

---

# 🎙️ Advanced Voice Architecture

ULTRON's voice system is designed around configurable speech recognition, AI processing, and speech synthesis.

### Speech Recognition
- Gemini Live audio processing.
- Local Whisper-based speech recognition.
- Configurable transcription providers.
- Multilingual speech recognition.

### Speech Synthesis
- Gemini native voice generation.
- ElevenLabs integration.
- Piper neural voice synthesis.
- Operating-system voice support.
- Configurable speech providers.

### Voice Interaction Features
- Real-time conversational audio.
- Wake-word activation.
- Push-to-talk functionality.
- Audio device selection.
- Microphone testing and live input monitoring.
- Speaker selection and output volume control.
- Echo protection.
- Voice customization.
- Language-aware speech generation.
- Animated avatar lip synchronization.

---

# ⚙️ Intelligent HUD & User Interface

ULTRON features a dedicated graphical interface designed to bring its intelligence and system activity into one visual environment.

### Interactive HUD
- Futuristic command-center interface.
- Animated assistant avatar.
- Three-dimensional reactor core visualization.
- Real-time audio waveform.
- System performance gauges.
- CPU, RAM, and GPU monitoring.
- Temperature telemetry.
- Network activity visualization.
- Conversational transcript.
- Dynamic content display.
- Task and routine management panels.

### Animated Avatar
- Real-time lip synchronization.
- Facial animation.
- Eye movement and blinking.
- Contextual facial expressions.
- Visual listening and thinking states.
- Speaking and idle animations.

### Customization
- Assistant name customization.
- User name customization.
- Voice selection.
- Interface color customization.
- HUD appearance settings.
- Configurable interaction controls.

---

# 🛰️ Background Monitoring & Intelligent Routines

ULTRON includes a configurable routine engine that allows selected operations to happen automatically.

### Scheduled Routines
- One-time reminders.
- Weekly schedules.
- Monthly schedules.
- Repeating intervals.
- Startup-triggered instructions.
- Background tasks after periods of inactivity.

### Opening Briefing
ULTRON can provide a personalized briefing containing:
- Current time.
- Previous session context.
- News and relevant updates.
- Configurable briefing topics.

### Intelligent Check-ins
- Context-aware check-ins.
- Configurable inactivity intervals.
- Background news monitoring.
- Scheduled notifications.
- User-defined quiet hours.

### Smart Reminders
Supports operating-system scheduling integrations:
- Windows Task Scheduler.
- macOS LaunchAgents.
- Linux systemd.

---

# 🌐 Web Intelligence & Information Retrieval

ULTRON integrates web-based information retrieval into its conversational environment.

### Multi-Mode Search
- General web search.
- News discovery.
- Technical research.
- Product price searches.
- Product comparisons.
- Information retrieval.

### Research & Content Processing
- Reads retrieved web pages.
- Extracts relevant information.
- Uses supporting source material.
- Produces structured findings.
- Displays results in the dynamic content panel.

### Background Topic Monitoring
Users can configure topics to monitor for new developments and receive relevant updates.

---

# 📱 Remote Connectivity & Device Integration

ULTRON includes a remote dashboard that allows supported devices on the same local network to interact with the assistant.

Features include:
- QR-code-based device pairing.
- Mobile dashboard access.
- Remote assistant controls.
- Authenticated device sessions.
- Session expiration.
- Device revocation.
- Optional HTTPS configuration.
- Protected remote command handling.

---

# 🔌 Modular Plugin & Extension Architecture

ULTRON is designed to be extensible.

Its modular architecture allows developers to introduce additional capabilities without restructuring the entire application.

### Plugin System
- Add functionality through individual Python modules.
- Automatic plugin discovery.
- Extend the assistant's available skills.
- Integrate external services.
- Add custom tools and handlers.

### Modular Components
The architecture separates major subsystems, including:
- Core intelligence.
- AI providers.
- Speech engines.
- GUI and HUD.
- Actions and computer control.
- Plugins.
- Memory.
- Background agents.
- Configuration.
- Research and information retrieval.

---

# 🛡️ Security, Reliability & User Control

ULTRON incorporates several safeguards to improve reliability and protect user-controlled operations.

### Security Features
- Configurable API credentials.
- Protected configuration files.
- Remote dashboard authentication.
- Secure token handling.
- Optional encrypted dashboard communication.
- Separation of external content from trusted instructions.
- Restrictions on background-agent permissions.

### Execution Safety
- Confirmation requirements for sensitive system operations.
- Undo support for supported changes.
- Application process verification.
- Tool-result verification.
- Explicit reporting of failed or unverified actions.
- Protection against unintended application termination.

### Reliability
- AI model fallback mechanisms.
- Provider availability handling.
- Request timeouts.
- Background task checkpoints.
- Session continuity.
- Graceful handling of unsupported operating-system capabilities.

ULTRON aims to distinguish between an action that was requested, one that was executed, and one whose outcome was actually verified.

---

# 💻 Cross-Platform Architecture

ULTRON is designed to support:

- Windows.
- macOS.
- Linux.

Its modular system accommodates platform-specific integrations while maintaining a common conversational and intelligence architecture.

Some desktop automation, device access, and system-management capabilities depend on operating-system permissions and available integrations.

---

# 🔮 Development Philosophy

ULTRON is built around several principles:

1. **Modularity:** Every major subsystem should remain independently extensible.
2. **Autonomy:** AI should be capable of completing meaningful multi-step tasks.
3. **User Control:** Sensitive operations should remain under user control.
4. **Adaptability:** Users should be able to choose their AI providers and execution environment.
5. **Continuity:** Memory and context should extend beyond individual conversations.
6. **Transparency:** The assistant should communicate what it actually accomplished.
7. **Extensibility:** New capabilities should be integrable without rebuilding the entire system.

---

# 🚀 The Vision

ULTRON represents an ongoing effort to build a more capable form of personal artificial intelligence.

A system that can understand natural language, observe its environment, remember relevant information, investigate complex subjects, control supported applications, automate workflows, and operate through a unified intelligent interface.

The long-term vision extends beyond software: connecting artificial intelligence with physical hardware, embedded systems, robotics, and real-world automation.

---

### ⚡ ULTRON

*ProjectJarvisTech.*

## Using Claude (Anthropic) or DeepSeek instead of Gemini

This fork adds a native **Anthropic Claude** provider (`providers/llm_anthropic.py`),
talking to Claude's own Messages API with full tool calling, image input and streaming.

1. Run `python main.py`. On the first-run screen you can leave the Gemini key empty.
2. Open **⚙ → ENGINE & PROVIDERS**.
3. For the conversation engine choose the pipeline (speech-to-text → LLM → voice) and,
   in the **LLM** slot, pick **Anthropic Claude**. Paste your key from
   console.anthropic.com and choose a model (`claude-haiku-5-5` answers fastest;
   press REFRESH to list every model on your account). Press TEST.
4. Optionally point background requests (screen reading, research, agents) at the
   same provider in that panel.

**DeepSeek** needed no new code: pick **DeepSeek** in the same LLM slot and paste your
key from platform.deepseek.com (model `deepseek-chat`).

Note: grounded web search ("SEARCH" tier) still uses Google, because it relies on
Gemini's grounding metadata.
