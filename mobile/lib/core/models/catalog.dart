// Modelos do catalogo, conforme `GameRead`/`PlatformRead` da API.

/// Rotulos de genero legiveis. O catalogo guarda os generos em ASCII
/// (ex.: "Acao"); exibimos a grafia correta sem mexer nos dados da API.
const Map<String, String> _genreLabels = <String, String>{
  'acao': 'Ação',
  'acao e aventura': 'Ação e Aventura',
  'rpg de acao': 'RPG de Ação',
  'estrategia': 'Estratégia',
  'quebra-cabeca': 'Quebra-Cabeça',
  'simulacao': 'Simulação',
  'sobrevivencia': 'Sobrevivência',
};

/// Rotulo de genero legivel (mantem o valor original quando nao ha traducao).
String genreLabel(String? value) {
  if (value == null || value.isEmpty) return value ?? '';
  return _genreLabels[value.trim().toLowerCase()] ?? value;
}

/// Simbolos das moedas suportadas nas ofertas (mesmo mapa do portal web).
const Map<String, String> _currencySymbols = <String, String>{
  'BRL': r'R$',
  'USD': r'US$',
  'EUR': '€',
};

/// Oferta de compra de um jogo (link de loja parceira / afiliado).
class Offer {
  const Offer({
    required this.id,
    required this.store,
    required this.url,
    this.priceCents,
    this.currency = 'BRL',
    this.edition,
    this.platform,
  });

  final int id;
  final String store;
  final String url;
  final int? priceCents;
  final String currency;
  final String? edition;

  /// Console vendido nesta oferta (ex.: "Nintendo Switch 2").
  final Platform? platform;

  /// Preco formatado (ex.: "R$ 199,90"); string vazia quando nao houver preco.
  String get priceLabel {
    final int? cents = priceCents;
    if (cents == null) return '';
    final String digits = (cents ~/ 100).toString();
    final String decimals = (cents % 100).toString().padLeft(2, '0');
    // Agrupa milhares com ponto: 1234 -> "1.234".
    final StringBuffer grouped = StringBuffer();
    for (int i = 0; i < digits.length; i++) {
      if (i > 0 && (digits.length - i) % 3 == 0) grouped.write('.');
      grouped.write(digits[i]);
    }
    final String symbol = _currencySymbols[currency] ?? currency;
    return '$symbol $grouped,$decimals';
  }

  factory Offer.fromJson(Map<String, dynamic> json) {
    final Map<String, dynamic>? platform = json['platform'] as Map<String, dynamic>?;
    return Offer(
      id: json['id'] as int,
      store: json['store'] as String,
      url: json['url'] as String,
      priceCents: json['price_cents'] as int?,
      currency: json['currency'] as String? ?? 'BRL',
      edition: json['edition'] as String?,
      platform: platform == null ? null : Platform.fromJson(platform),
    );
  }
}

/// Plataforma/console onde um jogo esta disponivel.
class Platform {
  const Platform({required this.id, required this.name, this.manufacturer});

  final int id;
  final String name;
  final String? manufacturer;

  factory Platform.fromJson(Map<String, dynamic> json) {
    return Platform(
      id: json['id'] as int,
      name: json['name'] as String,
      manufacturer: json['manufacturer'] as String?,
    );
  }
}

/// Plataforma de um jogo, com a edicao opcional (ex.: "Deluxe").
class GamePlatform {
  const GamePlatform({required this.platform, this.edition});

  final Platform platform;
  final String? edition;

  factory GamePlatform.fromJson(Map<String, dynamic> json) {
    return GamePlatform(
      platform: Platform.fromJson(json['platform'] as Map<String, dynamic>),
      edition: json['edition'] as String?,
    );
  }
}

/// Jogo do catalogo.
class Game {
  const Game({
    required this.id,
    required this.title,
    required this.slug,
    this.genre,
    this.description,
    this.coverUrl,
    this.releaseDate,
    this.isNewRelease = false,
    this.developer,
    this.publisher,
    this.platforms = const <GamePlatform>[],
    this.offers = const <Offer>[],
  });

  final int id;
  final String title;
  final String slug;
  final String? genre;
  final String? description;
  final String? coverUrl;
  final DateTime? releaseDate;
  final bool isNewRelease;
  final String? developer;
  final String? publisher;
  final List<GamePlatform> platforms;

  /// Ofertas de compra (links de afiliado), somente as ativas.
  final List<Offer> offers;

  /// Nomes das plataformas, prontos para exibir em badges.
  List<String> get platformNames =>
      platforms.map((GamePlatform item) => item.platform.name).toList(growable: false);

  factory Game.fromJson(Map<String, dynamic> json) {
    final Object? releaseDate = json['release_date'];
    final List<dynamic> rawPlatforms = json['platforms'] as List<dynamic>? ?? const <dynamic>[];
    final List<dynamic> rawOffers = json['offers'] as List<dynamic>? ?? const <dynamic>[];
    return Game(
      id: json['id'] as int,
      title: json['title'] as String,
      slug: json['slug'] as String,
      genre: json['genre'] as String?,
      description: json['description'] as String?,
      coverUrl: json['cover_url'] as String?,
      releaseDate: releaseDate is String ? DateTime.tryParse(releaseDate) : null,
      isNewRelease: json['is_new_release'] as bool? ?? false,
      developer: json['developer'] as String?,
      publisher: json['publisher'] as String?,
      platforms: rawPlatforms
          .map((dynamic item) => GamePlatform.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
      offers: rawOffers
          .map((dynamic item) => Offer.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}

/// Pagina de resultados da busca do catalogo.
class GamePage {
  const GamePage({
    required this.items,
    required this.total,
    required this.page,
    required this.pageSize,
  });

  final List<Game> items;
  final int total;
  final int page;
  final int pageSize;

  factory GamePage.fromJson(Map<String, dynamic> json) {
    final List<dynamic> rawItems = json['items'] as List<dynamic>? ?? const <dynamic>[];
    return GamePage(
      items: rawItems.map((dynamic item) => Game.fromJson(item as Map<String, dynamic>)).toList(),
      total: json['total'] as int,
      page: json['page'] as int,
      pageSize: json['page_size'] as int,
    );
  }
}
