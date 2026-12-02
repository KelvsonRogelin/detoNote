# DetoNOTE

Biblioteca gamer pessoal: catálogo de jogos, detonados (guias), backlog, progresso e avaliações. O projeto é composto por três camadas que compartilham o mesmo backend:

| Camada | Tecnologia | Pasta |
| --- | --- | --- |
| API + Portal web + Backoffice | FastAPI, SQLAlchemy 2, Alembic, Jinja2 + HTMX | [`backend/`](backend/) |
| App mobile | Flutter (Android / iOS) | [`mobile/`](mobile/) |

A **API REST** (`/api/v1/*`) é consumida pelo app mobile. O **portal web** (`/`) é o site público do jogador, e o **backoffice** (`/admin/*`) é o painel administrativo usado para cadastrar jogos, ofertas e publicar detonados.

> Todo o conteúdo carregado por `python -m app.seed` é **fictício** e serve apenas para demonstração.

---

## Índice

- [Requisitos](#requisitos)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Backend (API + Portal + Backoffice)](#backend-api--portal--backoffice)
- [Rotas principais](#rotas-principais)
- [Usuários de demonstração](#usuários-de-demonstração)
- [App mobile (Flutter)](#app-mobile-flutter)
- [Testes](#testes)
- [Deploy em produção (Docker)](#deploy-em-produção-docker)
- [Variáveis de ambiente](#variáveis-de-ambiente)
- [Convenções do projeto](#convenções-do-projeto)

---

## Requisitos

- **Python 3.11+** (o backend é testado com 3.13)
- **Docker** — usado para subir o PostgreSQL de desenvolvimento ([`docker-compose.dev.yml`](docker-compose.dev.yml))
- **Flutter** com **Dart 3.11+** (apenas para o app mobile)

O banco é **PostgreSQL** tanto no desenvolvimento quanto em produção. A única diferença entre os ambientes é a `DATABASE_URL`.

---

## Estrutura do projeto

```
gamehub/
├── backend/
│   ├── alembic/                 # migrações do banco
│   ├── app/
│   │   ├── admin/               # backoffice (autenticação + rotas)
│   │   ├── api/v1/              # API REST consumida pelo app
│   │   ├── core/                # config e segurança (JWT, hash de senha)
│   │   ├── db/                  # engine/sessão SQLAlchemy
│   │   ├── models/              # modelos ORM
│   │   ├── schemas/             # schemas Pydantic (contratos da API)
│   │   ├── static/              # CSS, JS, imagens e downloads
│   │   ├── templates/           # portal web (web/) e backoffice (admin/)
│   │   ├── web/                 # portal do jogador (rotas + sessão)
│   │   ├── main.py              # aplicação FastAPI
│   │   └── seed.py              # dados de demonstração
│   ├── tests/                   # testes (pytest)
│   ├── alembic.ini
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── Dockerfile               # imagem de producao
│   └── .dockerignore
├── Caddyfile                    # HTTPS automatico + reverse proxy
├── docker-compose.yml           # stack de producao (db + app + caddy)
├── docker-compose.dev.yml       # PostgreSQL de desenvolvimento
└── mobile/                      # app Flutter
    ├── lib/
    │   ├── core/                # config, modelos, rede, tema, storage
    │   ├── features/            # auth, explore, library, guides, home, profile
    │   ├── shared/widgets/      # widgets reutilizáveis
    │   └── main.dart
    ├── test/                    # testes (flutter test)
    └── pubspec.yaml
```

---

## Backend (API + Portal + Backoffice)

### 1. Criar o ambiente virtual e instalar dependências

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Em Linux/macOS use `python3 -m venv .venv` e `.venv/bin/python -m pip install -r requirements.txt`.

### 2. Subir o PostgreSQL de desenvolvimento

O dev roda com a **mesma imagem do PostgreSQL usada em produção**. Só o banco vai para o Docker — a aplicação continua rodando nativa, mantendo o hot reload.

Execute a partir da **raiz do projeto**:

```powershell
docker compose -f docker-compose.dev.yml up -d
```

O banco fica em `localhost:5432` (usuário, senha e base: `gamehub`). Para parar: `docker compose -f docker-compose.dev.yml down`.

### 3. Configurar as variáveis de ambiente

Copie o exemplo e ajuste os valores:

```powershell
copy .env.example .env
```

O `.env` **não é versionado**. O exemplo já aponta para o Postgres local, então em desenvolvimento não precisa de nenhuma alteração. Para rodar sem Docker, descomente a linha do SQLite no `.env`.

### 4. Aplicar as migrações do banco

```powershell
.venv\Scripts\python.exe -m alembic upgrade head
```

### 5. Carregar os dados de demonstração (opcional, mas recomendado)

```powershell
.venv\Scripts\python.exe -m app.seed          # cria/atualiza os dados de demo
.venv\Scripts\python.exe -m app.seed --reset  # apaga e recria apenas os dados de demo
```

### 6. Subir o servidor

```powershell
.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

- Portal web: <http://localhost:8000>
- Backoffice: <http://localhost:8000/admin>
- Documentação da API (Swagger): <http://localhost:8000/api/docs>
- Health check: <http://localhost:8000/api/v1/health>

Use `--host 0.0.0.0` para que o **app mobile em um aparelho físico** consiga acessar a API pela rede local.

---

## Rotas principais

### Portal web do jogador (`/`)

| Rota | Descrição |
| --- | --- |
| `/` | Landing para visitantes; dashboard personalizado para quem está logado |
| `/baixar` | Página de download do app |
| `/jogos` | Catálogo com busca e filtros |
| `/jogos/{slug}` | Detalhe do jogo (inclui a seção **Onde comprar**) |
| `/guias` · `/guias/{slug}` | Lista e leitura de detonados |
| `/entrar` · `/criar-conta` · `/sair` | Autenticação do jogador |
| `/esqueci-senha` · `/redefinir-senha` | Solicitação e troca de senha por link temporário |
| `/perfil` · `/perfil/senha` | Dados do jogador e troca de senha |
| `/minha-biblioteca` | Biblioteca pessoal (filtros, status, progresso) |

### Backoffice (`/admin`)

| Rota | Descrição |
| --- | --- |
| `/admin/login` · `/admin/logout` | Autenticação do administrador |
| `/admin` | Painel com resumo |
| `/admin/jogos` | CRUD de jogos, plataformas do jogo e ofertas de compra |
| `/admin/plataformas` | CRUD de plataformas |
| `/admin/guias` | CRUD de detonados e suas seções |
| `/admin/app` | Publicação do APK de produção |

### API REST (`/api/v1`)

| Método | Endpoint | Descrição |
| --- | --- | --- |
| `GET` | `/health` | Estado da API e do banco |
| `POST` | `/auth/register` | Cadastro de usuário |
| `POST` | `/auth/login` | Login (retorna token JWT) |
| `GET` | `/auth/me` | Perfil do usuário autenticado |
| `POST` | `/auth/password` | Troca de senha (usuário logado) |
| `POST` | `/auth/password/forgot` | Solicita link temporário de redefinição |
| `POST` | `/auth/password/reset` | Redefine a senha com token de uso único |
| `GET` | `/games` · `/games/{id}` | Catálogo com busca/filtros e detalhe do jogo |
| `GET` | `/guides` | Detonados publicados |
| `GET` · `POST` | `/library` | Lista e adiciona jogos à biblioteca |
| `GET` · `PATCH` | `/library/{game_id}` | Detalhe e atualização de um item da biblioteca |

Autenticação via header `Authorization: Bearer <token>`.

### E-mail de redefinição de senha

Configure no `backend/.env`:

- `PUBLIC_WEB_URL`: endereço web alcançável pelo usuário; use HTTPS em produção e o IP da máquina na rede local durante testes pelo Android.
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` e `SMTP_FROM_EMAIL`.
- `SMTP_STARTTLS` ou `SMTP_USE_SSL`, conforme o provedor.

Os links expiram em 30 minutos, são armazenados somente como hash e podem ser usados uma única vez. Em **produção** (`PASSWORD_RESET_SHOW_LINK=false`) a resposta da solicitação não revela se o e-mail existe.

Em **desenvolvimento** (`PASSWORD_RESET_SHOW_LINK=true`) não é preciso configurar SMTP: o portal/app exibem o botão **Definir nova senha agora** na tela. Esse atalho é independente do `DEBUG` — para testar o comportamento de produção sem derrubar o login (os cookies de sessão ficam `Secure` quando `DEBUG=false`), basta pôr `PASSWORD_RESET_SHOW_LINK=false`.

---

## Usuários de demonstração

Criados por `python -m app.seed`:

| Onde | E-mail | Senha |
| --- | --- | --- |
| Backoffice | `admin@gamehub.app` | `gamehub123` |
| App mobile / portal | `jogador@gamehub.app` | `gamehub123` |
| App mobile / portal | `ana@gamehub.app` | `gamehub123` |

---

## App mobile (Flutter)

### 1. Instalar as dependências

```powershell
cd mobile
flutter pub get
```

### 2. Apontar para a API

O endereço base da API é resolvido automaticamente em [`app_config.dart`](mobile/lib/core/config/app_config.dart):

- **Emulador Android** → `http://10.0.2.2:8000` (padrão)
- **iOS Simulator / Web / Desktop** → `http://127.0.0.1:8000` (padrão)
- **Aparelho físico** → informe o IP da sua máquina via `--dart-define`

```powershell
# Rodar em modo debug apontando para o IP da máquina na rede local
flutter run --dart-define=GAMEHUB_API_URL=http://192.168.0.10:8000
```

### 3. Gerar o APK de release

```powershell
flutter build apk --release --dart-define=GAMEHUB_API_URL=http://192.168.0.10:8000
```

O APK fica em `mobile/build/app/outputs/flutter-apk/app-release.apk`. Para publicá-lo na página `/baixar` do portal, copie o arquivo para `backend/app/static/downloads/detonote.apk`.

> O endereço da API é **embutido no APK** no momento do build. Ao mudar o IP do servidor, gere um novo APK.

---

## Testes

### Backend

```powershell
cd backend
.venv\Scripts\python.exe -m pytest
```

Cada teste roda contra um **SQLite em memória**, criado e descartado a cada caso (veja [`tests/conftest.py`](backend/tests/conftest.py)). É intencional: a suíte fica rápida e não exige o Postgres ligado. O schema vem dos mesmos modelos ORM usados pelas migrações, então os testes não dependem de banco externo.

### App mobile

```powershell
cd mobile
flutter analyze
flutter test
```

---

## Deploy em produção (Docker)

A stack de produção está em [`docker-compose.yml`](docker-compose.yml): **PostgreSQL + aplicação + Caddy**. O Caddy emite e renova o certificado HTTPS (Let's Encrypt) sozinho, então basta o domínio apontar para o servidor.

> **Atualização da VPS existente:** siga o procedimento oficial em [`docs/DEPLOY_PRODUCAO.md`](docs/DEPLOY_PRODUCAO.md). Ele exige backup do banco, comparação das configurações específicas da VPS e validação após o deploy. As instruções genéricas desta seção não substituem esse runbook; nunca copie um `.env` de exemplo sobre o arquivo de produção.

### 1. Preparar o servidor

- Docker e Docker Compose instalados
- Portas **80** e **443** livres
- Registro **DNS A** do domínio apontando para o IP do servidor

### 2. Criar o `.env` de produção

Na raiz do projeto (mesmo diretório do `docker-compose.yml`):

```
DOMAIN=seudominio.com
POSTGRES_PASSWORD=<senha-forte>
SECRET_KEY=<32+ bytes aleatorios>
SESSION_SECRET=<32+ bytes aleatorios>
PUBLIC_WEB_URL=https://seudominio.com
# SMTP usado nos e-mails de redefinicao de senha (obrigatorio em producao):
SMTP_HOST=smtp.seuprovedor.com
SMTP_PORT=587
SMTP_USERNAME=<usuario>
SMTP_PASSWORD=<senha-de-app>
SMTP_FROM_EMAIL=nao-responda@seudominio.com
```

Gere os segredos com:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

> Este `.env` é **diferente** do `backend/.env` (usado só no desenvolvimento local) e não é versionado.

### 3. Subir a stack

```bash
docker compose up -d --build
```

O container da aplicação executa `alembic upgrade head` antes de iniciar o uvicorn, então as migrações são aplicadas automaticamente a cada deploy.

### 4. Criar o administrador do backoffice

```bash
docker compose exec app python -m app.seed
```

> O seed cria dados **fictícios** de demonstração. Em produção, use-o para criar o usuário admin e depois **troque a senha** (`admin@gamehub.app` / `gamehub123`) e remova os dados de exemplo pelo backoffice.

### 5. Publicar o app mobile

#### Assinatura do APK de release

O build de release usa uma keystore própria (nunca a de debug). Gere uma e guarde o arquivo em local seguro:

```bash
cd mobile/android
keytool -genkeypair -v -keystore app/upload-keystore.jks \
  -keyalg RSA -keysize 2048 -validity 10000 -alias detonote
```

Copie o modelo e preencha com a senha escolhida:

```bash
copy key.properties.example key.properties   # Linux/macOS: cp
```

```properties
storePassword=<senha da keystore>
keyPassword=<senha da chave>
keyAlias=detonote
storeFile=upload-keystore.jks
```

> `key.properties` e a keystore (`.jks`) **não são versionados**. Guarde a keystore: sem ela não é possível publicar atualizações do app. Sem o `key.properties`, o build de release cai na chave de debug (serve apenas para testes locais).

#### Gerar e publicar

Gere o APK apontando para o domínio público:

```bash
cd mobile
flutter build apk --release --dart-define=GAMEHUB_API_URL=https://detonote.com.br
```

Publique o arquivo gerado em `mobile/build/app/outputs/flutter-apk/app-release.apk` pela tela autenticada `https://detonote.com.br/admin/app`, informando a versão e selecionando o APK. Não copie o arquivo para `backend/app/static/downloads`: em produção, o diretório pertence ao volume nomeado `apk_downloads`. O upload valida o APK, atualiza o link versionado de `/baixar` e não exige rebuild dos containers.

O HTTP em cleartext (`android:usesCleartextTraffic`) fica restrito aos builds de desenvolvimento ([`src/debug/AndroidManifest.xml`](mobile/android/app/src/debug/AndroidManifest.xml)): o APK de release só aceita HTTPS.

### Comandos do dia a dia

Antes de cada atualização, faça e valide um backup exclusivo do banco e revise o estado do Git e as configurações locais. Consulte [`docs/DEPLOY_PRODUCAO.md`](docs/DEPLOY_PRODUCAO.md) para os comandos completos de backup, comparação, atualização, validação e recuperação.

| Comando | Descrição |
| --- | --- |
| `docker compose config --quiet` | Valida o Compose sem imprimir segredos interpolados |
| `docker compose up -d --build` | Reconstrói e aplica uma atualização já revisada |
| `docker compose logs --tail=100 app` | Confere a inicialização e as migrações da aplicação |

Os volumes lógicos `pgdata`, `apk_downloads`, `support_uploads`, `caddy_data` e `caddy_config` guardam dados persistentes. Nunca os remova ou recrie durante atualizações normais.

---

## Variáveis de ambiente

Todas as configurações são lidas do arquivo `backend/.env` (veja [`backend/.env.example`](backend/.env.example)).

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `APP_NAME` | `DetoNOTE API` | Nome exibido na documentação da API |
| `DEBUG` | `true` | Modo de depuração |
| `DATABASE_URL` | `postgresql+psycopg://gamehub:gamehub@localhost:5432/gamehub` | Conexão do banco (PostgreSQL em dev e produção) |
| `SECRET_KEY` | valor de dev | Chave de assinatura dos tokens JWT (mín. 32 bytes) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `10080` | Validade do token do app (7 dias) |
| `SESSION_SECRET` | valor de dev | Chave do cookie de sessão do portal/backoffice |
| `CORS_ORIGINS` | `["*"]` | Origens liberadas |
| `APP_DOWNLOAD_URL` | `/static/downloads/detonote.apk` | Link do botão "Baixar o app" na página `/baixar` |

> Troque `SECRET_KEY`, `SESSION_SECRET` e a `DATABASE_URL` antes de qualquer implantação.
>
> No deploy conteinerizado essas variáveis são definidas no [`docker-compose.yml`](docker-compose.yml), que lê o `.env` da **raiz** do projeto. O `backend/.env` é usado apenas na execução local.

---

## Convenções do projeto

- **Idioma:** código e comentários em português (pt-BR), sem acentuação nos identificadores.
- **Backend:** padrão POST/Redirect/GET no portal e no backoffice; contratos da API definidos em `app/schemas/`.
- **Migrações:** toda alteração de modelo exige uma nova migração Alembic (`alembic revision --autogenerate -m "..."`).
- **App:** organização por *feature* (`data` / `state` / `presentation`), estado em `ChangeNotifier` + `InheritedNotifier`.
- **Nunca versionar:** `.env`, banco local (`*.db`), `.venv/`, artefatos de build do Flutter e o APK servido pelo portal — tudo já coberto pelo [`.gitignore`](.gitignore).
