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
- [Variáveis de ambiente](#variáveis-de-ambiente)
- [Convenções do projeto](#convenções-do-projeto)

---

## Requisitos

- **Python 3.11+** (o backend é testado com 3.13)
- **Flutter** com **Dart 3.11+** (apenas para o app mobile)
- Nada mais: o banco padrão é **SQLite** (arquivo local, zero configuração). Em produção basta trocar a `DATABASE_URL` para PostgreSQL.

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
│   └── requirements.txt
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

### 2. Configurar as variáveis de ambiente

Copie o exemplo e ajuste os valores:

```powershell
copy .env.example .env
```

O `.env` **não é versionado**. Em desenvolvimento os valores padrão já funcionam sem nenhuma alteração.

### 3. Aplicar as migrações do banco

```powershell
.venv\Scripts\python.exe -m alembic upgrade head
```

### 4. Carregar os dados de demonstração (opcional, mas recomendado)

```powershell
.venv\Scripts\python.exe -m app.seed          # cria/atualiza os dados de demo
.venv\Scripts\python.exe -m app.seed --reset  # apaga e recria apenas os dados de demo
```

### 5. Subir o servidor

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

### API REST (`/api/v1`)

| Método | Endpoint | Descrição |
| --- | --- | --- |
| `GET` | `/health` | Estado da API e do banco |
| `POST` | `/auth/register` | Cadastro de usuário |
| `POST` | `/auth/login` | Login (retorna token JWT) |
| `GET` | `/auth/me` | Perfil do usuário autenticado |
| `POST` | `/auth/password` | Troca de senha (usuário logado) |
| `GET` | `/games` · `/games/{id}` | Catálogo com busca/filtros e detalhe do jogo |
| `GET` | `/guides` | Detonados publicados |
| `GET` · `POST` | `/library` | Lista e adiciona jogos à biblioteca |
| `GET` · `PATCH` | `/library/{game_id}` | Detalhe e atualização de um item da biblioteca |

Autenticação via header `Authorization: Bearer <token>`.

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

O APK fica em `mobile/build/app/outputs/flutter-apk/app-release.apk`. Para publicá-lo na página `/baixar` do portal, copie o arquivo para `backend/app/static/downloads/gamehub.apk`.

> O endereço da API é **embutido no APK** no momento do build. Ao mudar o IP do servidor, gere um novo APK.

---

## Testes

### Backend

```powershell
cd backend
.venv\Scripts\python.exe -m pytest
```

### App mobile

```powershell
cd mobile
flutter analyze
flutter test
```

---

## Variáveis de ambiente

Todas as configurações são lidas do arquivo `backend/.env` (veja [`backend/.env.example`](backend/.env.example)).

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `APP_NAME` | `DetoNOTE API` | Nome exibido na documentação da API |
| `DEBUG` | `true` | Modo de depuração |
| `DATABASE_URL` | `sqlite:///.../gamehub.db` | Conexão do banco (troque para PostgreSQL em produção) |
| `SECRET_KEY` | valor de dev | Chave de assinatura dos tokens JWT (mín. 32 bytes) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `10080` | Validade do token do app (7 dias) |
| `SESSION_SECRET` | valor de dev | Chave do cookie de sessão do portal/backoffice |
| `CORS_ORIGINS` | `["*"]` | Origens liberadas |

> Troque `SECRET_KEY`, `SESSION_SECRET` e a `DATABASE_URL` antes de qualquer implantação.

---

## Convenções do projeto

- **Idioma:** código e comentários em português (pt-BR), sem acentuação nos identificadores.
- **Backend:** padrão POST/Redirect/GET no portal e no backoffice; contratos da API definidos em `app/schemas/`.
- **Migrações:** toda alteração de modelo exige uma nova migração Alembic (`alembic revision --autogenerate -m "..."`).
- **App:** organização por *feature* (`data` / `state` / `presentation`), estado em `ChangeNotifier` + `InheritedNotifier`.
- **Nunca versionar:** `.env`, banco local (`*.db`), `.venv/`, artefatos de build do Flutter e o APK servido pelo portal — tudo já coberto pelo [`.gitignore`](.gitignore).
