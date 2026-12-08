# Capas automáticas

O backoffice usa a API oficial da SteamGridDB para localizar capas verticais,
revisar correspondências e salvar imagens aprovadas no armazenamento local do
DetoNOTE. A chave é lida somente pelo backend.

## Configurar a chave

Na máquina de desenvolvimento, adicione a chave ao `backend/.env`:

```dotenv
STEAMGRIDDB_API_KEY=sua_chave_da_steamgriddb
```

O arquivo `.env` real não deve ser commitado. O exemplo versionado
`backend/.env.example` contém apenas a variável vazia.

Em produção, a variável deve ser definida no `.env` já existente no host.
`docker-compose.yml` encaminha `STEAMGRIDDB_API_KEY` ao contêiner sem gravar o
segredo na imagem. Não é necessário alterar o volume de capas nem fazer deploy
para desenvolver localmente.

## Acessar e executar

1. Entre no backoffice e abra **Capas automáticas** no menu lateral.
2. Use **Pré-visualizar todos sem capa** para consultar jogos do catálogo. A
   prévia não baixa imagens nem modifica `Game.cover_url`.
3. Correspondências exatas ou de alta confiança podem ser selecionadas para
   **Baixar teste dos selecionados**. O teste aceita no máximo 30 jogos.
4. Resultados ambíguos aparecem para revisão. Escolha o candidato e uma capa
   vertical antes de aprová-los. Se o candidato não tiver nenhuma imagem no
   padrão vertical 600 × 900, a revisão mostra as demais imagens disponíveis
   marcadas como **fora do padrão**, e você ainda pode aprovar uma delas.
5. Confira as capas locais do teste. Em seguida, use **Processar todas as
   correspondências aprovadas (lotes de 100)** para os demais resultados seguros.
6. Jogos sem resultado podem ser pesquisados novamente pelo botão de repetição.
   O processamento avança em lotes de até 100 jogos; após reiniciar ou
   recarregar a tela, use **Retomar processamento**.

Substituir uma capa requer que a prévia tenha incluído jogos com capa e que a
opção **Autorizar substituição de capas existentes** seja marcada no teste ou
no processamento completo. Por padrão, jogos com capa não entram na busca e
suas imagens não são alteradas.

## Relatório e armazenamento

Cada processamento oferece um relatório CSV com título, plataforma, resultado,
caminho local, status da correspondência e motivo de pendências.

Capas aprovadas são gravadas como `/static/img/games/<uuid>.<extensão>` e esse
caminho é associado ao jogo no campo `cover_url`. No desenvolvimento, os
arquivos ficam em `backend/app/static/img/games/`. Em produção, esse mesmo
diretório é montado no volume externo persistente `detonote_game_covers`;
nenhum volume novo é criado.

O download aceita somente JPEG, PNG ou WebP decodificável, com até 5 MB. Na
associação automática, imagens sem proporção de capa vertical são rejeitadas.
Quando a capa é escolhida manualmente na revisão, qualquer imagem válida é
aceita — inclusive fora do padrão 600 × 900 — e o catálogo a ajusta na
exibição. Arquivos idênticos já presentes são reutilizados. O CSV existente
continua aceitando URLs e caminhos `/static/...` sem alteração no formato.

Os dados de revisão (candidatos e opções de imagem) só são necessários enquanto
a capa não foi aplicada. Assim que uma capa é baixada e gravada em `cover_url`,
essas listas são descartadas para não ocupar espaço; quando o processamento
completo termina, o mesmo acontece com todos os itens do lote. O histórico leve
(status, resultado escolhido, caminho local e motivo) é mantido para o relatório.

## Migração e desenvolvimento

A automação cria tabelas de histórico e progresso. No banco de desenvolvimento,
aplique a migração com:

```powershell
cd backend
.venv\Scripts\python.exe -m alembic upgrade head
```

Isso não foi executado em banco de produção e não faz parte deste trabalho.
Qualquer atualização de produção deve seguir `docs/DEPLOY_PRODUCAO.md`, incluindo
backup prévio do PostgreSQL.
