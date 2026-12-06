"""Popula o banco com dados de DEMONSTRACAO.

IMPORTANTE
----------
Todo o conteudo criado aqui e FICTICIO e serve apenas para desenvolvimento.
Os textos dos guias sao originais e resumidos; as capas locais foram fornecidas
para testar a exibicao do catalogo durante o desenvolvimento.

Uso:
    alembic upgrade head
    python -m app.seed          # cria/atualiza os dados de demo
    python -m app.seed --reset  # apaga e recria apenas os dados de demo
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.challenges import compute_end_date, today
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    Challenge,
    ChallengeStatus,
    ChallengeUnit,
    Game,
    GameOffer,
    GamePlatform,
    GameStatus,
    Guide,
    GuideSection,
    GuideStatus,
    GuideType,
    Platform,
    PlayCheckin,
    Priority,
    Review,
    ReviewVisibility,
    SpoilerLevel,
    User,
    UserGame,
)

DEMO_TAG = "[demo]"
# Dominios reservados (ex.: .local) sao recusados pelo validador de e-mail,
# por isso os dados de demonstracao usam um dominio valido.
ADMIN_EMAIL = "admin@gamehub.app"
ADMIN_PASSWORD = "gamehub123"
PLAYER_EMAIL = "jogador@gamehub.app"
PLAYER_PASSWORD = "gamehub123"
PLAYER_TWO_EMAIL = "ana@gamehub.app"
PLAYER_TWO_PASSWORD = "gamehub123"

PLATFORMS = [
    ("Nintendo Switch", "Nintendo"),
    ("PlayStation 5", "Sony"),
    ("Xbox Series X|S", "Microsoft"),
    ("PC", "Multiplataforma"),
]

# Dados de demonstracao. Capas locais de demonstracao ficam em app/static/img/games.
GAMES = [
    {
        "title": "The Legend of Zelda: Breath of the Wild",
        "slug": "zelda-breath-of-the-wild",
        "genre": "Aventura",
        "release_date": date(2017, 3, 3),
        "developer": "Nintendo EPD",
        "publisher": "Nintendo",
        "platforms": ["Nintendo Switch"],
        "description": f"{DEMO_TAG} Registro de demonstracao do catalogo, usado no exemplo principal do documento de produto.",
    },
    {
        "title": "Hollow Knight",
        "slug": "hollow-knight",
        "genre": "Metroidvania",
        "cover_url": "/static/img/games/hollow-knight.jpg",
        "release_date": date(2017, 2, 24),
        "developer": "Team Cherry",
        "publisher": "Team Cherry",
        "platforms": ["Nintendo Switch", "PC"],
        "description": f"{DEMO_TAG} Registro de demonstracao para testes de exploracao de generos.",
    },
    {
        "title": "Elden Ring",
        "slug": "elden-ring",
        "genre": "RPG de ação",
        "release_date": date(2022, 2, 25),
        "developer": "FromSoftware",
        "publisher": "Bandai Namco",
        "platforms": ["PlayStation 5", "Xbox Series X|S", "PC"],
        "description": f"{DEMO_TAG} Registro de demonstracao para testes de multiplataforma.",
    },
    {
        "title": "Celeste",
        "slug": "celeste",
        "genre": "Plataforma",
        "cover_url": "/static/img/games/celeste.jpg",
        "release_date": date(2018, 1, 25),
        "developer": "Maddy Makes Games",
        "publisher": "Maddy Makes Games",
        "platforms": ["Nintendo Switch", "PC"],
        "description": f"{DEMO_TAG} Jogo de plataforma preciso, usado para testes de progresso na biblioteca.",
    },
    {
        "title": "Hades",
        "slug": "hades",
        "genre": "Roguelike",
        "release_date": date(2020, 9, 17),
        "developer": "Supergiant Games",
        "publisher": "Supergiant Games",
        "platforms": ["Nintendo Switch", "PC"],
        "description": f"{DEMO_TAG} Exemplo de roguelike com foco em repeticao e progressao.",
    },
    {
        "title": "Stardew Valley",
        "slug": "stardew-valley",
        "genre": "Simulação",
        "release_date": date(2016, 2, 26),
        "developer": "ConcernedApe",
        "publisher": "ConcernedApe",
        "platforms": ["Nintendo Switch", "PC"],
        "description": f"{DEMO_TAG} Exemplo de simulacao de fazenda, util para status pausado.",
    },
    {
        "title": "God of War Ragnarök",
        "slug": "god-of-war-ragnarok",
        "genre": "Ação-aventura",
        "release_date": date(2022, 11, 9),
        "developer": "Santa Monica Studio",
        "publisher": "Sony Interactive Entertainment",
        "platforms": ["PlayStation 5"],
        "description": f"{DEMO_TAG} Exemplo de exclusivo de console para a lista de desejos.",
    },
    {
        "title": "Baldur's Gate 3",
        "slug": "baldurs-gate-3",
        "genre": "RPG",
        "cover_url": "/static/img/games/baldurs-gate-3.jpg",
        "release_date": date(2023, 8, 3),
        "developer": "Larian Studios",
        "publisher": "Larian Studios",
        "platforms": ["PlayStation 5", "PC"],
        "description": f"{DEMO_TAG} Exemplo de RPG longo, usado para testes de progresso parcial.",
    },
    {
        "title": "Metroid Dread",
        "slug": "metroid-dread",
        "genre": "Metroidvania",
        "release_date": date(2021, 10, 8),
        "developer": "MercurySteam",
        "publisher": "Nintendo",
        "platforms": ["Nintendo Switch"],
        "description": f"{DEMO_TAG} Segundo titulo de metroidvania para comparacao no catalogo.",
    },
    {
        "title": "Super Mario Odyssey",
        "slug": "super-mario-odyssey",
        "genre": "Plataforma",
        "release_date": date(2017, 10, 27),
        "developer": "Nintendo EPD",
        "publisher": "Nintendo",
        "platforms": ["Nintendo Switch"],
        "description": f"{DEMO_TAG} Exemplo de plataforma 3D concluido, usado nos testes de filtro.",
    },
    {
        "title": "Cyberpunk 2077",
        "slug": "cyberpunk-2077",
        "genre": "RPG de ação",
        "release_date": date(2020, 12, 10),
        "developer": "CD Projekt Red",
        "publisher": "CD Projekt",
        "platforms": ["PlayStation 5", "Xbox Series X|S", "PC"],
        "description": f"{DEMO_TAG} Exemplo de jogo abandonado no historico da biblioteca.",
    },
    {
        "title": "Sekiro: Shadows Die Twice",
        "slug": "sekiro",
        "genre": "Ação",
        "release_date": date(2019, 3, 22),
        "developer": "FromSoftware",
        "publisher": "Activision",
        "platforms": ["PlayStation 5", "Xbox Series X|S", "PC"],
        "description": f"{DEMO_TAG} Exemplo de jogo de acao com alta dificuldade, no backlog com prioridade baixa.",
    },
]

# Biblioteca de demonstracao.
# Tupla: (slug do jogo, status, plataforma, progresso, prioridade, platina, anotacao)
PLAYER_LIBRARY = [
    ("zelda-breath-of-the-wild", GameStatus.PLAYING, "Nintendo Switch", 25, None, False, f"{DEMO_TAG} Explorando Hyrule aos poucos."),
    ("elden-ring", GameStatus.WANT_TO_PLAY, "PlayStation 5", 0, Priority.HIGH, False, None),
    ("hollow-knight", GameStatus.COMPLETED, "PC", 100, None, True, None),
    ("celeste", GameStatus.PLAYING, "Nintendo Switch", 50, None, False, None),
    ("hades", GameStatus.COMPLETED, "PC", 100, None, False, f"{DEMO_TAG} Zerado algumas vezes."),
    ("stardew-valley", GameStatus.PAUSED, "Nintendo Switch", 25, None, False, None),
    ("god-of-war-ragnarok", GameStatus.WANT_TO_PLAY, "PlayStation 5", 0, Priority.MEDIUM, False, None),
    ("metroid-dread", GameStatus.COMPLETED, "Nintendo Switch", 100, None, True, None),
    ("cyberpunk-2077", GameStatus.DROPPED, "PC", 25, None, False, f"{DEMO_TAG} Abandonado por enquanto."),
    ("sekiro", GameStatus.WANT_TO_PLAY, "PC", 0, Priority.LOW, False, None),
    ("baldurs-gate-3", GameStatus.PLAYING, "PC", 50, None, False, None),
    ("super-mario-odyssey", GameStatus.COMPLETED, "Nintendo Switch", 100, None, False, None),
]

PLAYER_TWO_LIBRARY = [
    ("elden-ring", GameStatus.PLAYING, "PC", 75, None, False, None),
    ("baldurs-gate-3", GameStatus.COMPLETED, "PC", 100, None, True, None),
    ("stardew-valley", GameStatus.PLAYING, "PC", 50, None, False, None),
]

# Desafios de demonstracao. Uma vez que o progresso e derivado da biblioteca
# (jogos concluidos dentro do periodo), estes exemplos cobrem os tres estados:
# um concluido, um em andamento e um nao cumprido.
# Tupla: (titulo, meta de jogos, dias atras do inicio, valor, unidade)
PLAYER_CHALLENGES = [
    ("Zerar 4 jogos em 1 mês", 4, 15, 1, ChallengeUnit.MONTHS),
    ("Zerar 10 jogos em 1 ano", 10, 20, 1, ChallengeUnit.YEARS),
    ("Zerar 5 jogos em 3 dias", 5, 10, 3, ChallengeUnit.DAYS),
]

PLAYER_TWO_CHALLENGES = [
    ("Zerar 2 jogos em 1 mês", 2, 15, 1, ChallengeUnit.MONTHS),
]

# Dias de check-in consecutivos (incluindo hoje), para demonstrar a constancia.
PLAYER_CHECKIN_DAYS = 3
PLAYER_TWO_CHECKIN_DAYS = 1

# Avaliacoes de demonstracao.
# Tupla: (slug do jogo, nota, titulo, texto, tem_spoiler, visibilidade)
PLAYER_REVIEWS = [
    ("hollow-knight", 9, f"{DEMO_TAG} Excelente exploração", "Texto de demonstração de review privada, usado apenas para desenvolvimento.", False, ReviewVisibility.PRIVATE),
    ("hades", 10, f"{DEMO_TAG} Viciante do começo ao fim", "Texto de demonstração de review pública para testar as listagens.", False, ReviewVisibility.PUBLIC),
    ("metroid-dread", 8, f"{DEMO_TAG} Ritmo excelente", "Texto de demonstração de review, breve e direto.", False, ReviewVisibility.PUBLIC),
    ("super-mario-odyssey", 9, f"{DEMO_TAG} Diversão garantida", "Texto de demonstração de review, útil para testes de ordenação por nota.", False, ReviewVisibility.PRIVATE),
    ("cyberpunk-2077", 6, f"{DEMO_TAG} Não me pegou", "Texto de demonstração de review de um jogo que acabei abandonando.", False, ReviewVisibility.PRIVATE),
]

PLAYER_TWO_REVIEWS = [
    ("baldurs-gate-3", 10, f"{DEMO_TAG} O melhor RPG dos últimos anos", "Texto de demonstração de review da segunda conta.", True, ReviewVisibility.PUBLIC),
    ("elden-ring", 9, f"{DEMO_TAG} Desafiador e recompensador", "Texto de demonstração de review da segunda conta.", False, ReviewVisibility.PUBLIC),
]

# Detonados/guias de demonstracao.
# Cobre os sete tipos de guia, os quatro status e os tres niveis de spoiler,
# para dar variedade suficiente a listagem e a pagina de detalhe.
# Os textos sao ORIGINAIS e resumidos (nada e copiado de guias de terceiros).
GUIDES = [
    {
        "game": "zelda-breath-of-the-wild",
        "title": "Detonado: os primeiros passos em Hyrule",
        "slug": "zelda-botw-detonado-inicial",
        "type": GuideType.WALKTHROUGH,
        "summary": f"{DEMO_TAG} Percurso inicial: do despertar no Planalto até a primeira vila.",
        "spoiler_level": SpoilerLevel.LIGHT,
        "status": GuideStatus.PUBLISHED,
        "sections": [
            (
                "1. Despertar e o Planalto",
                "Comece explorando o Planalto com calma: colete tudo o que encontrar, acenda "
                "fogueiras para descansar e suba na torre para revelar o mapa ao redor. Não tenha "
                "pressa — este trecho funciona como um tutorial do mundo aberto.",
            ),
            (
                "2. Primeiros santuários",
                "Resolva os santuários próximos para ganhar os primeiros orbes e trocá-los por "
                "corações ou estamina. Cada santuário ensina uma mecânica que volta a aparecer "
                "no restante da jornada.",
            ),
            (
                "3. Descida do Planalto",
                "Depois de liberar o parapente, desça em direção às ruínas e siga as estradas até "
                "a primeira vila. Ative as torres e os santuários pelo caminho para facilitar a volta.",
            ),
            (
                "4. Rumo à primeira vila",
                "Na vila, adquira roupas adequadas ao clima, converse com os moradores e libere o "
                "primeiro ponto de viagem rápida. A partir daqui o mundo se abre de vez.",
            ),
        ],
    },
    {
        "game": "hollow-knight",
        "title": "Dicas rápidas para as primeiras áreas",
        "slug": "hollow-knight-dicas-iniciais",
        "type": GuideType.TIPS,
        "summary": f"{DEMO_TAG} Respostas curtas para dúvidas comuns no começo do jogo.",
        "spoiler_level": SpoilerLevel.NONE,
        "status": GuideStatus.PUBLISHED,
        "sections": [
            (
                "Onde comprar o mapa",
                "O mapa de cada região é vendido por um comerciante que aparece na primeira área. "
                "Fale com ele para liberar as peças e depois compre as atualizações das zonas que visitar.",
            ),
            (
                "Como aumentar a vida",
                "A vida extra vem de máscaras escondidas pelo mapa e em trechos secretos. Explorar "
                "com calma rende mais que correr direto para o objetivo.",
            ),
            (
                "Vale a pena guardar Geo?",
                "Sim. Reserve o Geo para amuletos e para os espaços de encaixe. É melhor comprar "
                "aos poucos do que gastar tudo de uma vez em itens cosméticos.",
            ),
        ],
    },
    {
        "game": "celeste",
        "title": "Detonado completo de Celeste",
        "slug": "celeste-detonado-completo",
        "type": GuideType.WALKTHROUGH,
        "summary": f"{DEMO_TAG} Passo a passo por capítulo, com as mecânicas introduzidas em cada um.",
        "spoiler_level": SpoilerLevel.NONE,
        "status": GuideStatus.PUBLISHED,
        "sections": [
            ("Capítulo 1 — Cidade Antiga", "Aprenda o básico: salto, dash e escalada. Aqui o jogo apresenta o painel de controle de cada mecânica, então use este capítulo para pegar o ritmo."),
            ("Capítulo 2 — Sítio Antigo", "O vento passa a empurrar a personagem e a precisão aumenta. Planeje o dash considerando a direção do vento antes de saltar."),
            ("Capítulo 3 — Resort Celestial", "Introduz o salto em paredes e o cuidado com o timing. Observe o cenário para achar rotas alternativas mais seguras."),
            ("Capítulo 4 — Ravina Dourada", "Nuvens servem de plataforma temporária. Não pare em cima delas por muito tempo e use o dash na hora certa."),
            ("Capítulo 5 — Templo dos Espelhos", "Combina o que você já aprendeu com um novo recurso de deslocamento. Boa hora para revisitar mecânicas anteriores."),
            ("Capítulo 6 — Reflexão", "Capítulo mais narrativo, com menos plataforma difícil. Aproveite para ouvir os diálogos e entender o arco da protagonista."),
        ],
    },
    {
        "game": "super-mario-odyssey",
        "title": "Guia de luas: por onde começar",
        "slug": "super-mario-odyssey-guia-de-luas",
        "type": GuideType.COLLECTIBLES,
        "summary": f"{DEMO_TAG} Como organizar a caça às luas escondidas em cada reino.",
        "spoiler_level": SpoilerLevel.LIGHT,
        "status": GuideStatus.PUBLISHED,
        "sections": [
            ("Luas de história", "Cada reino entrega algumas luas pela progressão natural. Colete essas primeiro: elas liberam o Reino seguinte sem esforço extra."),
            ("Luas escondidas por reino", "Depois da história, volte aos reinos para as luas escondidas. Preste atenção em detalhes do cenário e em personagens que aparecem fora de hora."),
            ("Dicas de movimentação", "Domine o arremesso do chapéu e os saltos encadeados: várias luas só aparecem quando você chega a um ponto alto ou distante."),
            ("Checklist por reino", "Mantenha uma lista simples de reinos já concluídos para não repetir buscas e saber onde ainda faltam luas."),
        ],
    },
    {
        "game": "hades",
        "title": "Guia de armas e bênçãos",
        "slug": "hades-guia-de-armas-e-bencaos",
        "type": GuideType.SYSTEM,
        "summary": f"{DEMO_TAG} Como escolher armas, combinar bênçãos e evoluir fora das runs.",
        "spoiler_level": SpoilerLevel.NONE,
        "status": GuideStatus.PUBLISHED,
        "sections": [
            ("Escolhendo a arma", "Cada arma tem um ritmo diferente: espada e escudo são mais diretos, arco e canhão pedem posicionamento. Comece pela que você achar mais confortável."),
            ("Bênçãos que combinam", "Prefira conjuntos que reforçam o mesmo estilo — ataque, maldição ou defesa. Espalhar bênçãos sem foco costuma render menos dano."),
            ("Melhorias permanentes", "Use os recursos ganhos fora das runs para evoluir o espelho e liberar melhorias. Investir nas mesmas categorias acelera as vitórias seguintes."),
        ],
    },
    {
        "game": "stardew-valley",
        "title": "Primeiro ano na fazenda",
        "slug": "stardew-valley-primeiro-ano",
        "type": GuideType.MISSION,
        "summary": f"{DEMO_TAG} Roteiro de temporadas para organizar plantio, ferramentas e amizades.",
        "spoiler_level": SpoilerLevel.NONE,
        "status": GuideStatus.PUBLISHED,
        "sections": [
            ("Preparando a fazenda", "Limpe uma área pequena e plante sementes baratas para recuperar o investimento rápido. Guarde parte da colheita para as encomendas do quadro."),
            ("Primeira colheita e lucro", "Diversifique só depois de ter renda estável. Um canteiro de cada vez evita gastar todas as sementes e ficar sem dinheiro no meio da temporada."),
            ("Ferramentas e mina", "Suba o nível das ferramentas aos poucos e visite a mina nos dias de chuva. Minérios valem mais cedo do que parecem."),
            ("Eventos e amizades", "Participe dos festivais e presenteie os moradores com itens que combinam com cada um. Amizades liberam receitas e atalhos úteis."),
        ],
    },
    {
        "game": "sekiro",
        "title": "Guia de chefes: deflexão e postura",
        "slug": "sekiro-guia-de-chefes",
        "type": GuideType.BOSS,
        "summary": f"{DEMO_TAG} Estratégia geral para chefes: trabalhar a postura em vez da vida.",
        "spoiler_level": SpoilerLevel.FULL,
        "status": GuideStatus.PUBLISHED,
        "sections": [
            ("Padrões de deflexão", "A maioria dos golpes tem ritmo fixo. Aprenda a sequência e defenda no tempo certo em vez de fugir: a postura do inimigo sobe mais rápido assim."),
            ("Postura e pressão", "Encha a barra de postura com golpes e deflexões seguidos. Recuar demais zera o progresso, então mantenha pressão constante e só cure quando estiver seguro."),
            ("Chefes opcionais", "Chefes opcionais costumam dar recompensas que facilitam a jornada principal. Encare-os quando estiver confortável com o ritmo do combate."),
            ("Ferramentas úteis", "Protéticos e itens de arremesso quebram a guarda e dão abertura. Use-os nos momentos de esquiva impossível para virar o confronto."),
        ],
    },
    {
        "game": "metroid-dread",
        "title": "Mapa das regiões e ordem sugerida",
        "slug": "metroid-dread-mapa-das-regioes",
        "type": GuideType.MAP,
        "summary": f"{DEMO_TAG} Visão geral das áreas, portas e ordem que o jogo sugere.",
        "spoiler_level": SpoilerLevel.NONE,
        "status": GuideStatus.PUBLISHED,
        "sections": [
            ("Regiões e progressão", "O jogo conduz quase sempre para a área seguinte. Se travar, volte e reveja portas trancadas que exigem habilidades recentes."),
            ("Portas e atalhos", "Marque no mapa as portas que ainda não consegue abrir. O jogo é cheio de atalhos que encurtam muito o caminho depois que a habilidade certa aparece."),
        ],
    },
    {
        "game": "cyberpunk-2077",
        "title": "Guia rápido de progressão",
        "slug": "cyberpunk-2077-guia-de-progressao",
        "type": GuideType.TIPS,
        "summary": f"{DEMO_TAG} Ordem de missões, build inicial e como ganhar dinheiro sem grind.",
        "spoiler_level": SpoilerLevel.NONE,
        "status": GuideStatus.PUBLISHED,
        "sections": [
            ("Ordem de missões", "Comece pelas missões principais até liberar melhorias básicas e depois faça as secundárias por região. Assim você sobe de nível sem enfrentar áreas acima do seu."),
            ("Build e equipamentos", "Escolha um atributo principal e invista nele. Uma build focada resolve mais situações do que uma distribuição equilibrada."),
            ("Dinheiro e crafting", "Venda equipamentos marcados como comuns e guarde os lendários para desmontar. O crafting compensa mais que comprar pronto."),
        ],
    },
    {
        "game": "god-of-war-ragnarok",
        "title": "Guia de colecionáveis dos reinos",
        "slug": "god-of-war-ragnarok-guia-de-colecionaveis",
        "type": GuideType.COLLECTIBLES,
        "summary": f"{DEMO_TAG} Um mapa de apoio para artefatos, corvos e baús lendários.",
        "spoiler_level": SpoilerLevel.LIGHT,
        "status": GuideStatus.PUBLISHED,
        "sections": [
            ("Corvos e artefatos", "Ouça os sons do cenário: os corvos ficam em pontos altos e artefatos costumam ficar perto de ruínas. Anote o reino antes de sair para não deixar nada para trás."),
            ("Baús lendários", "Baús lendários quase sempre exigem um pequeno puzzle ou um miniboss nas proximidades. Recompensam com equipamentos que valem a visita."),
            ("Missões favoritas", "Missões favoritas aparecem conforme você explora. Conclua-as por último em cada reino para não perder nenhuma referência a colecionáveis próximos."),
        ],
    },
    {
        "game": "elden-ring",
        "title": "Guia de chefe: o primeiro grande obstáculo",
        "slug": "elden-ring-guia-primeiro-chefe",
        "type": GuideType.BOSS,
        "summary": f"{DEMO_TAG} Estratégia genérica: preparação, padrões de ataque e janelas de punição.",
        "spoiler_level": SpoilerLevel.FULL,
        "status": GuideStatus.DRAFT,
        "sections": [
            ("Preparação", "Liste equipamentos, consumíveis e atributos recomendados antes do confronto. Um pouco de preparo evita repetir a tentativa muitas vezes."),
            ("Padrões de ataque", "Observe os golpes, o tempo de resposta e como esquivar. Cada chefe tem um ritmo, e o primeiro passo é decorá-lo."),
            ("Janelas de punição", "Depois de cada sequência existe um intervalo curto para atacar. Priorize esses momentos em vez de trocar golpes abertos."),
        ],
    },
    {
        "game": "baldurs-gate-3",
        "title": "Guia de classes para iniciantes",
        "slug": "baldurs-gate-3-guia-de-classes",
        "type": GuideType.SYSTEM,
        "summary": f"{DEMO_TAG} Visão geral das classes, multiclasse e montagem de equipe.",
        "spoiler_level": SpoilerLevel.NONE,
        "status": GuideStatus.REVIEW,
        "sections": [
            ("Visão geral das classes", "Cada classe tem um papel: dano, suporte ou controle. Escolha primeiro o estilo de jogo e depois os detalhes."),
            ("Multiclasse", "Multiclasse abre combinações fortes, mas atrasa os recursos principais. Reserve para personagens que você já entende bem."),
            ("Equipe recomendada", "Uma equipe equilibrada cobre dano, cura e utilidade. Ajuste conforme o tipo de encontro que está enfrentando."),
        ],
    },
    {
        "game": "metroid-dread",
        "title": "Roteiro antigo: 100% em uma passada",
        "slug": "metroid-dread-guia-100-por-cento",
        "type": GuideType.WALKTHROUGH,
        "summary": f"{DEMO_TAG} Exemplo de guia arquivado, mantido apenas para testes do backoffice.",
        "spoiler_level": SpoilerLevel.FULL,
        "status": GuideStatus.ARCHIVED,
        "sections": [
            ("Antes de começar", "Roteiro para coletar tudo em uma única passada, sem voltar de novo às áreas."),
            ("Itens obrigatórios e opcionais", "Separe o que é necessário para avançar do que é bônus, para não perder tempo em becos sem saída."),
        ],
    },
]


# Ofertas de compra de demonstracao.
# Os links sao FICTICIOS (example.com) e servem apenas para ilustrar o recurso
# de afiliado; nenhuma loja real e referenciada.
# Tupla: (loja, url, preco em centavos, plataforma, edicao)
GAME_OFFERS = {
    "zelda-breath-of-the-wild": [
        ("Nintendo eShop", "https://example.com/afiliado/nintendo-eshop/zelda-breath-of-the-wild", 29900, "Nintendo Switch", None),
        ("Loja Parceira", "https://example.com/afiliado/parceira/zelda-breath-of-the-wild", 27490, "Nintendo Switch", "Edição física"),
    ],
    "hollow-knight": [
        ("Steam", "https://example.com/afiliado/steam/hollow-knight", 4699, "PC", None),
        ("Nintendo eShop", "https://example.com/afiliado/nintendo-eshop/hollow-knight", 5990, "Nintendo Switch", None),
    ],
    "elden-ring": [
        ("Steam", "https://example.com/afiliado/steam/elden-ring", 24900, "PC", None),
        ("PlayStation Store", "https://example.com/afiliado/playstation-store/elden-ring", 27990, "PlayStation 5", None),
        ("Xbox Store", "https://example.com/afiliado/xbox-store/elden-ring", 25900, "Xbox Series X|S", None),
    ],
    "celeste": [
        ("Steam", "https://example.com/afiliado/steam/celeste", 3699, "PC", None),
    ],
    "hades": [
        ("Steam", "https://example.com/afiliado/steam/hades", 5999, "PC", None),
        ("Nintendo eShop", "https://example.com/afiliado/nintendo-eshop/hades", 6490, "Nintendo Switch", None),
    ],
    "god-of-war-ragnarok": [
        ("PlayStation Store", "https://example.com/afiliado/playstation-store/god-of-war-ragnarok", 34990, "PlayStation 5", None),
    ],
    "baldurs-gate-3": [
        ("Steam", "https://example.com/afiliado/steam/baldurs-gate-3", 19990, "PC", None),
        ("PlayStation Store", "https://example.com/afiliado/playstation-store/baldurs-gate-3", 24990, "PlayStation 5", None),
    ],
    "stardew-valley": [
        ("Steam", "https://example.com/afiliado/steam/stardew-valley", 2499, "PC", None),
    ],
    "metroid-dread": [
        ("Nintendo eShop", "https://example.com/afiliado/nintendo-eshop/metroid-dread", 29900, "Nintendo Switch", None),
    ],
    "super-mario-odyssey": [
        ("Nintendo eShop", "https://example.com/afiliado/nintendo-eshop/super-mario-odyssey", 29900, "Nintendo Switch", None),
    ],
    "cyberpunk-2077": [
        ("Steam", "https://example.com/afiliado/steam/cyberpunk-2077", 19999, "PC", None),
    ],
    "sekiro": [
        ("Steam", "https://example.com/afiliado/steam/sekiro", 27900, "PC", None),
    ],
}


def _get_or_create_platform(db: Session, name: str, manufacturer: str) -> Platform:
    platform = db.scalar(select(Platform).where(Platform.name == name))
    if platform is None:
        platform = Platform(name=name, manufacturer=manufacturer)
        db.add(platform)
        db.flush()
    return platform


def _get_or_create_game(db: Session, data: dict, platforms: dict[str, Platform]) -> Game:
    game = db.scalar(select(Game).where(Game.slug == data["slug"]))
    if game is None:
        game = Game(
            title=data["title"],
            slug=data["slug"],
            genre=data.get("genre"),
            cover_url=data.get("cover_url"),
            description=data["description"],
            release_date=data["release_date"],
            developer=data["developer"],
            publisher=data["publisher"],
        )
        db.add(game)
        db.flush()
    else:
        game.genre = data.get("genre")
        if data.get("cover_url"):
            game.cover_url = data["cover_url"]

    existing = {gp.platform.name for gp in game.platforms}
    for platform_name in data["platforms"]:
        if platform_name not in existing:
            db.add(GamePlatform(game_id=game.id, platform_id=platforms[platform_name].id))
    db.flush()
    return game


def _get_or_create_user(
    db: Session, name: str, email: str, password: str, username: str, *, is_admin: bool
) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            name=name,
            username=username,
            email=email,
            password_hash=hash_password(password),
            is_admin=is_admin,
        )
        db.add(user)
        db.flush()
    else:
        user.is_admin = is_admin
        # Contas de demonstracao criadas antes do username recebem um agora.
        if user.username is None:
            user.username = username
    return user


def _get_or_create_guide(db: Session, game: Game, author: User, data: dict) -> Guide:
    guide = db.scalar(select(Guide).where(Guide.slug == data["slug"]))
    if guide is not None:
        return guide

    guide = Guide(
        game_id=game.id,
        author_id=author.id,
        title=data["title"],
        slug=data["slug"],
        type=data["type"],
        summary=data["summary"],
        spoiler_level=data["spoiler_level"],
        status=data["status"],
        source=f"{DEMO_TAG} conteúdo original de demonstração",
        license="Conteúdo próprio (demo)",
    )
    db.add(guide)
    db.flush()

    for position, (title, content) in enumerate(data["sections"], start=1):
        db.add(GuideSection(guide_id=guide.id, title=title, position=position, content=content))
    db.flush()
    return guide


def _seed_library(
    db: Session,
    user: User,
    definitions: list[tuple],
    games: dict[str, Game],
    platforms: dict[str, Platform],
) -> int:
    """Cria os registros de biblioteca do usuario a partir da lista de demo."""
    if db.scalar(select(UserGame).where(UserGame.user_id == user.id)):
        return 0

    now = datetime.now(timezone.utc)
    for slug, status, platform_name, progress, priority, platinum, note in definitions:
        entry = UserGame(
            user_id=user.id,
            game_id=games[slug].id,
            status=status,
            platform_id=platforms[platform_name].id,
            priority=priority,
            progress=progress,
            platinum_achieved=platinum,
            private_note=note,
        )
        if status is not GameStatus.WANT_TO_PLAY:
            entry.started_at = now - timedelta(days=30)
        if status is GameStatus.COMPLETED:
            entry.completed_at = now - timedelta(days=5)
        db.add(entry)
    db.flush()
    return len(definitions)


def _seed_reviews(
    db: Session,
    user: User,
    definitions: list[tuple],
    games: dict[str, Game],
) -> int:
    """Cria as avaliacoes de demo do usuario (regra: 1 por jogo)."""
    if db.scalar(select(Review).where(Review.user_id == user.id)):
        return 0

    for slug, score, title, body, spoilers, visibility in definitions:
        db.add(
            Review(
                user_id=user.id,
                game_id=games[slug].id,
                score=score,
                title=title,
                body=body,
                contains_spoilers=spoilers,
                visibility=visibility,
            )
        )
    db.flush()
    return len(definitions)


def _seed_challenges(db: Session, user: User, definitions: list[tuple]) -> int:
    """Cria desafios de demonstracao com periodos que ja comecaram."""
    if db.scalar(select(Challenge).where(Challenge.user_id == user.id)):
        return 0

    reference = today()
    for title, target, days_ago, value, unit in definitions:
        start = reference - timedelta(days=days_ago)
        db.add(
            Challenge(
                user_id=user.id,
                title=title,
                target_count=target,
                start_date=start,
                end_date=compute_end_date(start, value, unit),
                status=ChallengeStatus.ACTIVE,
            )
        )
    db.flush()
    return len(definitions)


def _seed_checkins(db: Session, user: User, days: int) -> int:
    """Registra check-ins nos ultimos `days` dias (incluindo hoje)."""
    if db.scalar(select(PlayCheckin).where(PlayCheckin.user_id == user.id)):
        return 0

    reference = today()
    for offset in range(days):
        db.add(PlayCheckin(user_id=user.id, checked_on=reference - timedelta(days=offset)))
    db.flush()
    return days


def _seed_offers(db: Session, games: dict[str, Game], platforms: dict[str, Platform]) -> int:
    """Cria as ofertas de demonstracao (links de afiliado ficticios)."""
    if db.scalar(select(GameOffer.id).limit(1)) is not None:
        return 0

    total = 0
    for slug, offers in GAME_OFFERS.items():
        game = games.get(slug)
        if game is None:
            continue
        for position, (store, url, price_cents, platform_name, edition) in enumerate(offers, start=1):
            platform = platforms.get(platform_name)
            db.add(
                GameOffer(
                    game_id=game.id,
                    store=store,
                    url=url,
                    price_cents=price_cents,
                    platform_id=platform.id if platform is not None else None,
                    edition=edition,
                    is_active=True,
                    position=position,
                )
            )
            total += 1
    db.flush()
    return total


def _wipe_demo(db: Session) -> None:
    """Remove apenas os registros de demonstracao (seguro para repetir)."""
    demo_emails = [ADMIN_EMAIL, PLAYER_EMAIL, PLAYER_TWO_EMAIL]
    for guide in db.scalars(select(Guide).where(Guide.source.like(f"{DEMO_TAG}%"))).all():
        db.delete(guide)
    # A biblioteca e as avaliacoes dos usuarios de demo saem por cascade (ORM).
    for user in db.scalars(select(User).where(User.email.in_(demo_emails))).all():
        db.delete(user)
    for game in db.scalars(select(Game).where(Game.slug.in_([g["slug"] for g in GAMES]))).all():
        db.delete(game)
    db.commit()


def seed(db: Session, *, reset: bool = False, verbose: bool = True) -> None:
    if reset:
        _wipe_demo(db)

    platforms = {name: _get_or_create_platform(db, name, maker) for name, maker in PLATFORMS}
    admin = _get_or_create_user(
        db, "Administrador DetoNOTE", ADMIN_EMAIL, ADMIN_PASSWORD, "admin", is_admin=True
    )
    player = _get_or_create_user(
        db, "Jogador Demo", PLAYER_EMAIL, PLAYER_PASSWORD, "jogador", is_admin=False
    )
    player_two = _get_or_create_user(
        db, "Ana Jogadora", PLAYER_TWO_EMAIL, PLAYER_TWO_PASSWORD, "ana", is_admin=False
    )

    games = {data["slug"]: _get_or_create_game(db, data, platforms) for data in GAMES}

    for data in GUIDES:
        _get_or_create_guide(db, games[data["game"]], admin, data)

    # Biblioteca e avaliacoes de demonstracao (regra: 1 registro por jogo).
    _seed_library(db, player, PLAYER_LIBRARY, games, platforms)
    _seed_library(db, player_two, PLAYER_TWO_LIBRARY, games, platforms)
    _seed_reviews(db, player, PLAYER_REVIEWS, games)
    _seed_reviews(db, player_two, PLAYER_TWO_REVIEWS, games)
    _seed_challenges(db, player, PLAYER_CHALLENGES)
    _seed_challenges(db, player_two, PLAYER_TWO_CHALLENGES)
    _seed_checkins(db, player, PLAYER_CHECKIN_DAYS)
    _seed_checkins(db, player_two, PLAYER_TWO_CHECKIN_DAYS)
    offers_count = _seed_offers(db, games, platforms)

    db.commit()

    if verbose:
        print("Dados de demonstração carregados:")
        print(f"  Backoffice : {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
        print(f"  App mobile : {PLAYER_EMAIL} / {PLAYER_PASSWORD}")
        print(f"  App mobile : {PLAYER_TWO_EMAIL} / {PLAYER_TWO_PASSWORD}")
        print(f"  Catálogo   : {len(GAMES)} jogos, {len(PLATFORMS)} plataformas")
        print(
            f"  Biblioteca : {len(PLAYER_LIBRARY)} jogos (player) + "
            f"{len(PLAYER_TWO_LIBRARY)} jogos (Ana)"
        )
        print(f"  Avaliações : {len(PLAYER_REVIEWS)} (player) + {len(PLAYER_TWO_REVIEWS)} (Ana)")
        print(
            f"  Desafios   : {len(PLAYER_CHALLENGES)} (player) + "
            f"{len(PLAYER_TWO_CHALLENGES)} (Ana), progresso pela biblioteca"
        )
        print(
            f"  Check-ins  : {PLAYER_CHECKIN_DAYS} dias (player) + "
            f"{PLAYER_TWO_CHECKIN_DAYS} dia (Ana)"
        )
        print(
            f"  Detonados  : {len(GUIDES)} guias "
            f"({sum(1 for g in GUIDES if g['status'] is GuideStatus.PUBLISHED)} publicados)"
        )
        print(f"  Ofertas    : {offers_count} links de afiliado (fictícios)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Carrega dados de demonstração do DetoNOTE.")
    parser.add_argument("--reset", action="store_true", help="apaga os dados de demo antes de recriar")
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        try:
            seed(db, reset=args.reset)
        except OperationalError as exc:
            print(
                "Banco de dados não inicializado. Rode as migrations primeiro:\n"
                "    alembic upgrade head\n\n"
                f"Detalhe: {exc}",
                file=sys.stderr,
            )
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
