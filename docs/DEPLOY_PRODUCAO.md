# Atualização do DetoNOTE em produção

Este é o procedimento oficial para atualizar a instalação existente do DetoNOTE na VPS HostGator. Ele pressupõe acesso SSH e uma instalação Docker Compose já funcional.

| Item | Valor conhecido |
| --- | --- |
| Servidor | VPS HostGator, Ubuntu 22.04 |
| Diretório do projeto | `/opt/detonote` |
| Repositório | `https://github.com/KelvsonRogelin/detoNote` |
| Branch de produção | `master` |
| Domínio principal | `https://detonote.com.br` |
| Stack | Docker Compose, PostgreSQL, FastAPI/Uvicorn e Caddy |

**Limite desta documentação:** nenhum comando foi executado na VPS. As informações acima sobre o ambiente e suas customizações foram fornecidas pelo responsável; os arquivos do GitHub foram inspecionados no repositório local. Portanto, este documento identifica explicitamente o que ainda precisa ser conferido no servidor.

## Divergências que exigem atenção

Não substitua arquivos de produção por cópias do GitHub sem comparar e preservar as customizações locais.

| Configuração | Informado sobre a VPS | Arquivo versionado no repositório | Ação |
| --- | --- | --- | --- |
| Caddy e `www` | O `Caddyfile` da VPS redireciona `www.detonote.com.br` para `detonote.com.br`. | O `Caddyfile` atual usa `{$DOMAIN}` e faz proxy para `app:8000`, mas não declara esse redirecionamento. | Preserve a regra da VPS. Se uma atualização recebida alterar `Caddyfile`, pare e faça uma mesclagem revisada antes do deploy. |
| Inicialização do app | A configuração da VPS foi informada como usando `exec uvicorn`, workers e volumes persistentes. | O Compose atual executa `alembic upgrade head && uvicorn ...`; não contém `exec` antes de `uvicorn`. | Compare a configuração local da VPS com a versão recebida. Não remova `exec`, workers nem volumes por substituição automática. |
| Workers | O Compose versionado lê `UVICORN_WORKERS`, com padrão `2`. | O valor efetivo configurado na VPS não foi inspecionado. | Preserve e confirme o valor local sem divulgar o conteúdo do `.env`. |
| `.env` | Existe configuração própria de produção, incluindo o domínio e segredos. | O arquivo não é versionado e seus valores não foram inspecionados. | Nunca sobrescreva, substitua ou versione esse arquivo. |
| Volumes | Devem persistir entre atualizações. | O Compose versionado declara `pgdata`, `game_covers` (externo), `apk_downloads`, `support_uploads`, `caddy_data` e `caddy_config`. | Confirme os mounts após o deploy. Não remova nem recrie volumes. |

O nome físico dos volumes Docker pode receber um prefixo do projeto Compose. Use `docker compose` e inspecione os mounts; não presuma o nome físico nem crie volumes substitutos.

## Arquivos e recursos protegidos

- `/opt/detonote/.env`: contém configurações e segredos da produção. Nunca copie `.env.example` sobre ele, nunca o inclua em commit e nunca publique sua saída em logs ou mensagens.
- `/opt/detonote/Caddyfile`: contém a configuração de HTTPS e o redirecionamento `www` específico da VPS. Preserve o arquivo e compare-o com o recebido do GitHub.
- `/opt/detonote/docker-compose.yml`: preserve migração Alembic na inicialização, `exec uvicorn` conforme configuração da VPS, quantidade de workers e todos os volumes persistentes.
- Backups de PostgreSQL, APKs de versões anteriores e cópias de configuração: nunca sobrescreva um arquivo existente nem apague backups antigos. Cada backup deve ter caminho e nome exclusivos.
- Volumes Compose: `pgdata`, `game_covers`, `apk_downloads`, `support_uploads`, `caddy_data` e `caddy_config`. São recursos persistentes, não artefatos descartáveis de build. O volume `game_covers` é **externo** (`detonote_game_covers`): não é criado nem removido pelo Compose.
- Chaves e arquivos de assinatura Android, como `upload-keystore.jks` e `key.properties`: não pertencem ao Git nem à VPS de aplicação. Mantenha-os protegidos no ambiente de build.

**Proibido em atualizações normais:**

- `git reset --hard`
- `git clean -fd`
- `docker compose down -v`
- `docker volume prune` ou `docker volume rm`
- Aplicar `git stash` antigo sem primeiro inspecionar seu conteúdo e validar a versão dos arquivos
- Usar `docker compose down` como etapa de atualização; atualize os serviços com `docker compose up -d --build`

## Checklist obrigatório antes de cada atualização

- [ ] Confirmar que a sessão está no servidor e diretório corretos (`/opt/detonote`).
- [ ] Conferir branch, commit e estado do Git; investigar toda alteração local antes de continuar.
- [ ] Conferir que `.env` existe sem imprimir seu conteúdo e que não será substituído.
- [ ] Fazer e validar um backup novo do PostgreSQL, usando nome exclusivo.
- [ ] Guardar cópias datadas do `Caddyfile` e `docker-compose.yml` atualmente instalados, fora do checkout do Git.
- [ ] Comparar as customizações locais com as alterações recebidas do GitHub, especialmente `Caddyfile` e `docker-compose.yml`.
- [ ] Se a atualização tocar uma configuração específica da VPS, parar para mesclar e validar; não prosseguir com substituição automática.
- [ ] Conferir espaço livre para o build e para novos backups sem remover arquivos existentes.
- [ ] Após atualizar o código, validar o Compose antes de reconstruir os containers.
- [ ] Depois do deploy, validar containers, migração, health check, HTTPS e redirecionamento `www`.

## Procedimento de atualização

Execute os comandos abaixo via SSH na VPS. Os exemplos usam Bash do Ubuntu.

### 1. Conferir o diretório e o estado do Git

```bash
cd /opt/detonote
pwd
git branch --show-current
git status --short --branch
git log -1 --format='%h %cs %s'
git stash list
```

O diretório deve ser `/opt/detonote` e a branch de produção deve ser `master`. Inspecione qualquer arquivo modificado ou não rastreado. É esperado que configurações específicas da VPS possam aparecer como modificadas.

Confira as diferenças locais de configuração:

```bash
git diff -- Caddyfile docker-compose.yml
```

Não use `git stash pop` ou `git stash apply` como atalho. Se for realmente necessário recuperar um stash, primeiro inspecione-o (`git stash show -p 'stash@{N}'`) e confira manualmente a compatibilidade com as versões atuais de cada arquivo.

Confirme a existência e as permissões do `.env` sem exibir seu conteúdo:

```bash
test -f .env
stat -c '%a %U:%G %n' .env
```

Não execute `cat .env`, não copie um arquivo de ambiente do repositório e não altere seus valores como parte de uma atualização comum.

### 2. Fazer backup antes de buscar ou aplicar atualizações

O backup deve ficar fora do checkout do Git. O exemplo abaixo cria um diretório com timestamp; se ele já existir, interrompe em vez de sobrescrever arquivos.

```bash
cd /opt/detonote
set -euo pipefail
umask 077

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_ROOT="$HOME/detonote-backups"
BACKUP_DIR="$BACKUP_ROOT/$STAMP"

test ! -e "$BACKUP_DIR" || {
  echo "O destino do backup já existe; escolha outro timestamp."
  exit 1
}

mkdir -p "$BACKUP_DIR"
cp -a Caddyfile docker-compose.yml "$BACKUP_DIR/"

docker compose exec -T db sh -ec \
  'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' \
  > "$BACKUP_DIR/postgres.dump"

test -s "$BACKUP_DIR/postgres.dump"
docker compose exec -T db pg_restore --list \
  < "$BACKUP_DIR/postgres.dump" > /dev/null
sha256sum "$BACKUP_DIR/postgres.dump" \
  > "$BACKUP_DIR/postgres.dump.sha256"

echo "Backup validado em: $BACKUP_DIR"
```

Esse backup é do banco, não do conteúdo dos volumes. Copie-o também para armazenamento seguro fora da VPS segundo a política operacional da equipe. Nunca apague backups antigos para liberar espaço; providencie espaço adicional.

O `.env` é intencionalmente excluído da cópia de configuração: não o imprima nem o sobrescreva. As cópias de `Caddyfile` e `docker-compose.yml` preservam o estado local para comparação e recuperação revisada.

### 3. Buscar e comparar as alterações recebidas

Só depois do backup:

```bash
git fetch origin
git status --short --branch
git log --oneline --decorate HEAD..origin/master
git diff --stat HEAD..origin/master
git diff HEAD..origin/master -- Caddyfile docker-compose.yml
```

Revise os demais arquivos alterados antes de atualizar. Compare os dois `git diff` de configuração: um mostra alterações locais em relação ao commit instalado; o outro mostra mudanças que viriam do GitHub.

Se `Caddyfile` ou `docker-compose.yml` aparecerem no diff recebido, **não faça o pull ainda**. Compare a cópia datada da VPS, a versão instalada e `origin/master`; mescle manualmente preservando:

- O redirecionamento de `www.detonote.com.br` para `detonote.com.br`.
- A migração Alembic antes de iniciar a aplicação.
- `exec uvicorn` e `UVICORN_WORKERS` conforme a configuração aprovada para a VPS.
- Os mounts e volumes persistentes listados neste documento.
- As demais configurações locais que tenham sido confirmadas pelo responsável.

Se não for possível provar que essas configurações foram preservadas, interrompa o deploy e peça revisão. Se o Git bloquear o pull por alterações locais, não force nem descarte as mudanças; resolva a divergência de forma revisada.

### 4. Atualizar e validar a configuração

Quando as alterações e as configurações específicas estiverem revisadas:

```bash
git pull --ff-only origin master
git status --short --branch
docker compose config --quiet
docker compose config --services
```

`docker compose config --quiet` valida a composição sem imprimir os valores interpolados do `.env`. Não compartilhe a saída de `docker compose config` sem revisão, pois ela pode conter segredos.

Confirme visualmente no `docker-compose.yml` final que continuam presentes:

- PostgreSQL e seu health check.
- A condição `service_healthy` para iniciar o app.
- A execução de `alembic upgrade head` antes do Uvicorn.
- `exec uvicorn`, workers e cabeçalhos de proxy da instalação da VPS.
- Os mounts de APK, capas de jogos e anexos de suporte e os volumes do banco/Caddy.

**Divergência conhecida:** a versão versionada inspecionada executa `uvicorn` sem `exec`. A VPS foi informada como usando `exec uvicorn`. Não trate esses estados como equivalentes; confira o arquivo final que será usado no servidor.

### 5. Reconstruir os serviços

```bash
docker compose up -d --build
```

O serviço `app` aplica `alembic upgrade head` no comando de inicialização. A tabela `app_releases` foi introduzida pela revisão `d5a8b7c21f90`; confirme a revisão atual pelos logs e pelo comando Alembic abaixo. Não execute `down -v` nem remova volumes antes ou depois do build.

## Validação obrigatória após o deploy

```bash
docker compose ps
docker compose logs --tail=100 app
docker compose exec -T app alembic current
docker compose exec -T caddy caddy validate \
  --config /etc/caddy/Caddyfile --adapter caddyfile
curl -fsS https://detonote.com.br/api/v1/health | python3 -c \
  'import json,sys; h=json.load(sys.stdin); ok=h["status"]=="ok" and h["database"]["connected"]; print("status:",h["status"],"database:",h["database"]["connected"]); sys.exit(0 if ok else 1)'
curl -sS -o /dev/null -w 'HTTP %{http_code}\n' https://detonote.com.br/
curl -sS -o /dev/null -w 'HTTP %{http_code} destino %{redirect_url}\n' \
  https://www.detonote.com.br/
```

Se o `Caddyfile` tiver sido alterado e mesclado após revisão, valide-o primeiro e só então recarregue a configuração:

```bash
docker compose exec -T caddy caddy reload \
  --config /etc/caddy/Caddyfile --adapter caddyfile
```

Não recarregue o Caddy com uma configuração que falhou na validação.

Confirme que:

- `db`, `app` e `caddy` estão em execução; o banco está healthy.
- Os logs do app mostram migração concluída e Uvicorn iniciado, sem traceback.
- `alembic current` retorna a revisão atual do banco.
- O health check retorna HTTP 200 e JSON com `"status":"ok"` e `"database":{"connected":true}`.
- A home retorna HTTP 200 por HTTPS.
- `www.detonote.com.br` redireciona para `https://detonote.com.br`.
- A tela de login do backoffice abre em `https://detonote.com.br/admin/login`.
- Os mounts do container continuam sendo volumes nomeados:

```bash
docker inspect "$(docker compose ps -q app)" \
  --format '{{range .Mounts}}{{println .Destination .Type .Name}}{{end}}'
```

Compare os destinos e nomes retornados com o Compose final. Em caso de falha, consulte `docker compose logs --tail=200 app caddy db`; não remova volumes nem backups como tentativa de correção.

## Publicar uma nova versão do APK

### Gerar o APK

No computador de build, use a keystore oficial e gere o release apontando para a API HTTPS de produção:

```bash
cd mobile
flutter build apk --release \
  --dart-define=GAMEHUB_API_URL=https://detonote.com.br
```

O arquivo gerado fica em:

```text
mobile/build/app/outputs/flutter-apk/app-release.apk
```

Use a mesma chave de assinatura das versões anteriores. Nunca envie a keystore ou `key.properties` ao GitHub ou para a VPS.

### Guardar o APK atual e publicar o novo

O upload substitui o arquivo publicado `detonote.apk`; o banco mantém somente o registro da versão atual. Antes de substituir uma versão existente, salve uma cópia dela junto aos backups, sem reutilizar ou sobrescrever um nome:

```bash
set -euo pipefail
umask 077
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR="$HOME/detonote-backups/apk-$STAMP"
test ! -e "$BACKUP_DIR" || {
  echo "O destino do backup já existe; escolha outro timestamp."
  exit 1
}
mkdir -p "$BACKUP_DIR"

curl -fL https://detonote.com.br/static/downloads/detonote.apk \
  -o "$BACKUP_DIR/detonote-before.apk"
test -s "$BACKUP_DIR/detonote-before.apk"
sha256sum "$BACKUP_DIR/detonote-before.apk" \
  > "$BACKUP_DIR/detonote-before.apk.sha256"
```

Em seguida:

1. Abra `https://detonote.com.br/admin/app` e entre com uma conta administradora.
2. Informe a versão do app no formulário e selecione `app-release.apk`.
3. Publique e confira na tela a versão, tamanho e SHA-256 registrados.
4. Abra `https://detonote.com.br/baixar`; confirme que o link do APK inclui `?v=<versão>`.
5. Baixe o APK pelo link e teste a instalação/abertura em um Android.

O backoffice exige um arquivo `.apk` válido, limitado a 300 MB. O arquivo é salvo atomicamente no volume `apk_downloads`, com nome fixo `detonote.apk`. A URL versionada reduz problemas de cache. O upload **não exige rebuild nem reinício dos containers**.

O dump do PostgreSQL guarda os metadados da versão e seu hash, mas **não contém o APK** do volume. Para restaurar uma versão anterior, publique novamente a cópia do APK correspondente pelo backoffice.

## Recuperação do banco

Use este procedimento somente para recuperação autorizada. A restauração substitui objetos e dados no banco atual; não apaga o volume Docker, mas é uma operação destrutiva para os dados posteriores ao backup escolhido.

1. Defina o caminho exato de um backup validado anteriormente. Substitua o timestamp pelo nome real; não use curingas:

```bash
BACKUP_DIR="$HOME/detonote-backups/<timestamp-do-backup-validado>"
test -f "$BACKUP_DIR/postgres.dump"
sha256sum -c "$BACKUP_DIR/postgres.dump.sha256"
docker compose exec -T db pg_restore --list \
  < "$BACKUP_DIR/postgres.dump" > /dev/null
```

2. Antes de restaurar, faça outro backup do estado atual usando o procedimento acima e um novo timestamp. Guarde esse caminho separadamente; não altere `BACKUP_DIR`, que continua apontando para o dump de recuperação, e não sobrescreva nenhum backup.
3. Pare somente a aplicação, mantendo PostgreSQL, Caddy e volumes:

```bash
docker compose stop app
```

4. Restaure o dump no banco configurado pelo Compose:

```bash
docker compose exec -T db sh -ec \
  'pg_restore --clean --if-exists --no-owner --exit-on-error \
   --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < "$BACKUP_DIR/postgres.dump"
```

5. Inicie o app, que executará a migração de inicialização, e valide os serviços:

```bash
docker compose up -d app
docker compose ps
docker compose logs --tail=100 app
docker compose exec -T app alembic current
curl -fsS https://detonote.com.br/api/v1/health | python3 -c \
  'import json,sys; h=json.load(sys.stdin); ok=h["status"]=="ok" and h["database"]["connected"]; print("status:",h["status"],"database:",h["database"]["connected"]); sys.exit(0 if ok else 1)'
```

Uma restauração antiga pode ser migrada para a versão atual quando o app iniciar. Não faça downgrade automático do Alembic e não restaure um dump sem conferir sua data, checksum e procedência.

## Resumo do Compose versionado

Esta tabela descreve o `docker-compose.yml` do repositório inspecionado. Ela não substitui a comparação com a configuração efetivamente instalada na VPS.

| Serviço/recurso | Configuração versionada |
| --- | --- |
| `db` | `postgres:17-alpine`, health check `pg_isready`, volume lógico `pgdata` |
| `app` | Migração Alembic antes do Uvicorn; proxy headers; workers por `UVICORN_WORKERS`, padrão `2` |
| APK | `apk_downloads:/app/app/static/downloads` |
| Capas dos jogos | `game_covers:/app/app/static/img/games` (volume externo `detonote_game_covers`) |
| Anexos de suporte | `support_uploads:/app/app/static/img/support` |
| Caddy | Portas 80/443; `Caddyfile` montado somente leitura; `caddy_data` e `caddy_config` persistentes |
| Outros volumes | `pgdata`, `game_covers`, `apk_downloads`, `support_uploads`, `caddy_data`, `caddy_config` |

No Compose versionado, o comando do app usa `sh -c "alembic upgrade head && uvicorn ..."`, sem `exec`. O `Caddyfile` versionado usa `{$DOMAIN}` e faz reverse proxy para `app:8000`, sem bloco explícito de redirecionamento `www`. Essas divergências precisam permanecer visíveis durante a revisão de cada atualização.
