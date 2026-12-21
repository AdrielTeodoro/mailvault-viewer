# MailVault Viewer 📬

> Visualizador e Leitor de E-mails Offline (`.eml` e `.msg`) com indexação local paralela, filtros avançados e suporte a **Modo Claro / Modo Escuro**.

Desenvolvido com **FastAPI**, **Tailwind CSS** e **JavaScript**, o **MailVault Viewer** opera **100% localmente e offline**, permitindo abrir, pesquisar e inspecionar acervos e backups de correio eletrônico sem depender de servidor de e-mail ou conexão com a internet.

---

## 🌟 Principais Recursos

- **Indexação Rápida com Cache Local:**
  - Varredura recursiva de pastas com leitura rápida de cabeçalhos em paralelo (`ThreadPoolExecutor`).
  - Cache local automático (`.mailvault_index.json`) para reaberturas instantâneas e barra de progresso em tempo real com ETA e velocidade.
- **Organização por Subpastas e Seleção Nativa:**
  - Detecção automática de subpastas reais do diretório selecionado (`inbox`, `sent`, `drafts`, etc.).
  - Botão de seleção via janela nativa do Windows (`tkinter.filedialog`) ou entrada manual de caminho.
- **Busca Instantânea e Filtros Avançados:**
  - Atalho de teclado `/` ou `Ctrl+K` para busca rápida e rolagem infinita paginada.
  - Filtros por intervalo de data e hora, atalhos de período (`Hoje`, `Últimos 7 dias`, `Últimos 30 dias`, `Este ano`), ano, campo específico (`Assunto`, `Remetente`, `Destinatário`), escopo de pastas e presença de anexos.
- **Leitor Seguro e Completo:**
  - Renderização HTML isolada em `iframe` estilo folha de alto contraste (legível mesmo quando o Modo Escuro está ativo), com suporte a imagens embutidas (`cid:`) e alternância para **Texto Puro**.
  - Download de anexos individuais, exportação do arquivo original (`.eml`/`.msg`), marcador de favoritos e impressão direta.
- **Experiência Desktop e Onboarding:**
  - Modo Claro / Escuro persistido em `localStorage`.
  - Tour interativo integrado acessível pelo botão **Tutorial** no cabeçalho.
  - Alocação automática de porta TCP livre em `127.0.0.1` e abertura automática no Google Chrome ou Mozilla Firefox.

---

## 🚀 Como Executar

### Pré-requisitos
- Python 3.10 ou superior

### Windows

1. **Instalar dependências:**
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

2. **Iniciar a aplicação:**
- Dê um clique duplo em **`iniciar_mailvault.bat`**

Ou diretamente pelo terminal:
```powershell
python main.py
```

### Linux / macOS

1. **Instalar dependências:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. **Iniciar a aplicação:**
```bash
python3 main.py
```

> **Nota (Debian/Ubuntu):** Pode ser necessário instalar os pacotes `python3-venv` e `python3-tk` (para o seletor gráfico de pastas via `tkinter`):
> ```bash
> sudo apt update && sudo apt install -y python3-venv python3-tk
> ```

O servidor local iniciará automaticamente em uma porta disponível (`127.0.0.1`) e abrirá a interface no navegador. Na primeira execução, o diretório `emails/` incluído com mensagens de demonstração será carregado automaticamente.

---

## 📦 Empacotamento Desktop (Windows)

Para gerar o executável standalone e o instalador Windows:

1. **Executável com PyInstaller:**
   Execute **`compilar_projeto.bat`** (ou use `pyinstaller MailVaultViewer.spec`). Os binários serão gerados em `dist/MailVaultViewer/`.
2. **Instalador com Inno Setup 6.x:**
   Abra o arquivo **`installer.iss`** no **Inno Setup Compiler** e compile (`Ctrl+F9`) para gerar `Instalador_MailVaultViewer.exe` em `installer_output/`.
3. **Ícone Personalizado (opcional):**
   Caso deseje substituir o ícone, coloque uma imagem `logo.png` (ou `logo.jpg`) na raiz e execute `python gerar_icone.py` para atualizar `icone.ico`.

---

## 📁 Estrutura do Projeto

```text
├── main.py                 # Backend FastAPI, indexador paralelo e launcher desktop
├── index.html              # Interface web principal e modais de tutorial/configuração
├── static/
│   ├── favicon.ico         # Favicon da aplicação
│   └── js/app.js           # Lógica de listagem, filtros, leitura e temas
├── emails/                 # Mensagens .eml de exemplo para demonstração
├── MailVaultViewer.spec    # Especificação de build do PyInstaller
├── compilar_projeto.bat    # Script automatizado de build desktop
├── iniciar_mailvault.bat   # Atalho de execução local
├── installer.iss           # Script do instalador Inno Setup
├── gerar_icone.py          # Utilitário de conversão de logo para .ico
├── icone.ico               # Ícone multi-resolução da aplicação
└── requirements.txt        # Dependências Python
```
